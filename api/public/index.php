<?php

declare(strict_types=1);

use Eulenpost\Book;
use Eulenpost\Evening;
use Eulenpost\Game;
use Eulenpost\Refused;
use Eulenpost\Store;

require __DIR__.'/../vendor/autoload.php';

const COOKIE = 'schluessel';

$config = getenv('CONFIG_DIR') ?: __DIR__.'/../../config';
$data = getenv('DATA_DIR') ?: __DIR__.'/../var';
$method = $_SERVER['REQUEST_METHOD'];
$path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);

$send = static function (int $status, mixed $body = null): never {
    http_response_code($status);
    header('Cache-Control: no-store');
    if (null !== $body) {
        header('Content-Type: application/json');
        echo json_encode($body, JSON_THROW_ON_ERROR | JSON_UNESCAPED_UNICODE);
    }
    exit;
};

$isLink = 'GET' === $method && str_starts_with($path, '/ich/');
// No redirect to /: an app on the iPhone home screen starts at the address it was added from, and it does not share cookies with Safari.
$open = static function () use ($send): never {
    $page = getenv('SITE_DIR').'/index.html';
    if (!is_file($page)) {
        // In development there is no build here, Vite serves the page at /.
        header('Location: /');
        $send(303);
    }
    header('Cache-Control: no-store');
    header('Content-Type: text/html; charset=utf-8');
    readfile($page);
    exit;
};

try {
    $players = json_decode((string) file_get_contents("$config/players.json"), true, flags: JSON_THROW_ON_ERROR);
    $playerWith = static fn (string $key): ?int => array_find_key($players, static fn (array $player) => hash_equals(mb_strtolower($player['key']), $key));

    // The personal link remembers the player. A wrong one still opens the app, as an invitation without the game.
    if ($isLink) {
        $key = mb_strtolower(rawurldecode(trim(substr($path, \strlen('/ich/')), '/')));
        if (null !== $playerWith($key)) {
            setcookie(COOKIE, $key, ['expires' => time() + 400 * 86400, 'path' => '/', 'secure' => 'https' === ($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? ''), 'httponly' => true, 'samesite' => 'Lax']);
        }
        $open();
    }

    $player = $playerWith($_COOKIE[COOKIE] ?? '') ?? $send(401, ['error' => 'Öffne zuerst deinen persönlichen Link.']);
    $store = new Store("$data/game.sqlite");
    $now = new DateTimeImmutable();
    $game = new Game(Evening::load("$config/evenings.json"), array_column($players, 'name'), $store, $now);
    $book = new Book($game, $store, $now);

    if ('GET' === $method && 1 === preg_match('~^/api/evenings/(\d+)/photos/([01])$~', $path, $match)) {
        $image = $book->photo($player, (int) $match[1], (int) $match[2]);
        header('Content-Type: image/jpeg');
        header('X-Content-Type-Options: nosniff');
        // Safe to cache forever: the app puts the version of the photo into the URL.
        header('Cache-Control: private, max-age=31536000, immutable');
        echo $image;
        exit;
    }

    if ('POST' === $method) {
        // An old tab may still show the other player, after both links were opened in one browser.
        if (isset($_GET['player']) && (string) $player !== $_GET['player']) {
            throw new Refused('Hier ist gerade jemand anderes angemeldet. Öffne deinen persönlichen Link neu.');
        }
        $isPhoto = 1 === preg_match('~^/api/evenings/(\d+)/photo$~', $path, $match);
        // CSRF protection: browsers send these content types to another origin only after a CORS preflight.
        if (($isPhoto ? 'image/jpeg' : 'application/json') !== ($_SERVER['CONTENT_TYPE'] ?? '')) {
            $send(415, ['error' => 'Das passt hier nicht.']);
        }
        $input = (string) file_get_contents('php://input');
        $body = $isPhoto ? null : json_decode($input, true);
        match (true) {
            $isPhoto => $book->paste($player, (int) $match[1], $input),
            '/api/acceptance' === $path => $game->accept($player),
            '/api/wish' === $path => $book->wish($player, $body['text'] ?? null),
            1 === preg_match('~^/api/evenings/(\d+)/(sentence|question|answer)$~', $path, $match) => $book->write($player, (int) $match[1], $match[2], $body['text'] ?? null, $body['question'] ?? null),
            1 === preg_match('~^/api/evenings/(\d+)/tips$~', $path, $match) => $game->submitTips($player, (int) $match[1], $body),
            1 === preg_match('~^/api/evenings/(\d+)/solution$~', $path, $match) => $game->enterSolution((int) $match[1], $body),
            default => $send(404, ['error' => 'Nicht gefunden.']),
        };
    } elseif ('GET' !== $method || '/api/state' !== $path) {
        $send(404, ['error' => 'Nicht gefunden.']);
    }
    $send(200, $game->stateFor($player) + ['book' => $book->stateFor($player)]);
} catch (Refused $refused) {
    $send($refused->status, ['error' => $refused->getMessage()]);
} catch (Throwable $error) {
    error_log((string) $error);
    if ($isLink) {
        $open();
    }
    $send(500, ['error' => 'Da ist etwas schiefgegangen. Versuch es gleich noch einmal.']);
}
