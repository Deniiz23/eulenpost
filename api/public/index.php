<?php

declare(strict_types=1);

use Eulenpost\Book;
use Eulenpost\Evening;
use Eulenpost\Game;
use Eulenpost\Refused;
use Eulenpost\Setup;
use Eulenpost\Store;

require __DIR__.'/../vendor/autoload.php';

const COOKIE = 'schluessel';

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

$remember = static function (string $key): void {
    setcookie(COOKIE, $key, ['expires' => time() + 400 * 86400, 'path' => '/', 'secure' => 'https' === ($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? ''), 'httponly' => true, 'samesite' => 'Lax']);
};
// CSRF protection: browsers send these content types to another origin only after a CORS preflight.
$readBody = static function (string $type) use ($send): string {
    if ($type !== ($_SERVER['CONTENT_TYPE'] ?? '')) {
        $send(415, ['error' => 'Das passt hier nicht.']);
    }

    return (string) file_get_contents('php://input');
};
$readJson = static fn (): mixed => json_decode($readBody('application/json'), true);

try {
    $store = new Store("$data/game.sqlite");
    $setup = new Setup($store);
    $players = $store->players();
    $playerWith = static fn (string $key): ?int => array_find_key($players, static fn (array $player) => hash_equals($player['key'], $key));

    // The personal link remembers the player. A wrong one still opens the app, as an invitation without the game.
    if ($isLink) {
        $key = trim(substr($path, \strlen('/ich/')), '/');
        if (null !== $playerWith($key)) {
            $remember($key);
        }
        $open();
    }

    $player = $playerWith($_COOKIE[COOKIE] ?? '');
    if ('/api/setup' === $path) {
        if ('POST' === $method) {
            $setup->save($player, $readJson());
            // Whoever sets up the game can come back and change it, even without a look at the links.
            $remember($store->players()[0]['key']);
            $player = 0;
        }
        $send(200, $setup->stateFor($player));
    }

    $player ?? $send(401, ['error' => 'Öffne zuerst deinen persönlichen Link.']);
    $now = new DateTimeImmutable();
    $plan = $store->plan();
    $game = new Game(Evening::all($plan['evenings']), array_column($players, 'name'), $store, $now);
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
        $body = $isPhoto ? $readBody('image/jpeg') : $readJson();
        match (true) {
            $isPhoto => $book->paste($player, (int) $match[1], $body),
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
    $send(200, $game->stateFor($player) + ['houses' => array_column($players, 'house'), 'plan' => $plan, 'book' => $book->stateFor($player)]);
} catch (Refused $refused) {
    $send($refused->status, ['error' => $refused->getMessage()]);
} catch (Throwable $error) {
    error_log((string) $error);
    if ($isLink) {
        $open();
    }
    $send(500, ['error' => 'Da ist etwas schiefgegangen. Versuch es gleich noch einmal.']);
}
