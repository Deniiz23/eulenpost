<?php

declare(strict_types=1);

namespace Eulenpost\Tests;

use PHPUnit\Framework\TestCase;

/** Access and routing: runs `public/index.php` in PHP's built-in web server. */
final class HttpTest extends TestCase
{
    private const string HOST = '127.0.0.1:8791';

    private static string $directory;
    /** @var resource */
    private static $server;

    public static function setUpBeforeClass(): void
    {
        self::$directory = sys_get_temp_dir().'/eulenpost-'.bin2hex(random_bytes(4));
        mkdir(self::$directory);
        copy(__DIR__.'/evenings.json', self::$directory.'/evenings.json');
        file_put_contents(self::$directory.'/players.json', '[{"name":"Erste","key":"key-1"},{"name":"Zweite","key":"Key-2"},{"name":"Dritte","key":"Müller"}]');
        file_put_contents(self::$directory.'/index.html', 'The app');
        self::$server = proc_open([\PHP_BINARY, '-S', self::HOST, __DIR__.'/../public/index.php'], [1 => ['file', '/dev/null', 'w'], 2 => ['file', '/dev/null', 'w']], $pipes, null, ['CONFIG_DIR' => self::$directory, 'DATA_DIR' => self::$directory, 'SITE_DIR' => self::$directory]);
        for ($i = 0; $i < 50 && !@fsockopen('127.0.0.1', 8791); ++$i) {
            usleep(50_000);
        }
    }

    public static function tearDownAfterClass(): void
    {
        proc_terminate(self::$server);
        array_map(unlink(...), glob(self::$directory.'/*'));
        rmdir(self::$directory);
    }

    public function testThePersonalLinkRemembersThePlayer(): void
    {
        [$status, $body, $headers] = $this->request('GET', '/ich/Key-2/');
        self::assertSame([200, 'The app'], [$status, $body]);
        self::assertMatchesRegularExpression('/Set-Cookie: schluessel=key-2;.*HttpOnly; SameSite=Lax/i', $headers);

        [$status, $body] = $this->request('GET', '/api/state', 'key-2');
        self::assertSame(200, $status);
        self::assertSame(1, json_decode($body, true)['me']);
    }

    public function testAPersonalLinkMayHaveAnUmlaut(): void
    {
        self::assertStringContainsString('Set-Cookie: schluessel=m%C3%BCller;', $this->request('GET', '/ich/M%C3%BCller')[2]);
    }

    public function testAWrongLinkStillOpensTheInvitation(): void
    {
        [$status, $body, $headers] = $this->request('GET', '/ich/key-2%20');
        self::assertSame([200, 'The app'], [$status, $body]);
        self::assertStringNotContainsString('Set-Cookie', $headers);
    }

    public function testStrangersSeeNothing(): void
    {
        self::assertSame(401, $this->request('GET', '/api/state')[0]);
        self::assertSame(401, $this->request('GET', '/api/state', 'wrong')[0]);
        self::assertSame(401, $this->request('POST', '/api/evenings/1/tips', body: '{}')[0]);
    }

    public function testOtherSitesCannotPostForms(): void
    {
        self::assertSame(415, $this->request('POST', '/api/acceptance', 'key-1', '{}', 'text/plain')[0]);
        self::assertSame(200, $this->request('POST', '/api/acceptance', 'key-1', '{}')[0]);
    }

    public function testPhotosAreSentAndServedAsJpeg(): void
    {
        self::assertSame(415, $this->request('POST', '/api/evenings/1/photo', 'key-1', '{}')[0]);
        self::assertSame(200, $this->request('POST', '/api/evenings/1/photo', 'key-1', BookTest::JPEG, 'image/jpeg')[0]);
        [$status, $body, $headers] = $this->request('GET', '/api/evenings/1/photos/0', 'key-1');
        self::assertSame([200, BookTest::JPEG], [$status, $body]);
        self::assertStringContainsString('Content-Type: image/jpeg', $headers);
        self::assertSame(404, $this->request('GET', '/api/evenings/1/photos/0', 'key-2')[0]);
        self::assertSame(401, $this->request('GET', '/api/evenings/1/photos/0')[0]);
    }

    public function testAnOldTabCannotWriteForTheOtherPlayer(): void
    {
        self::assertSame(409, $this->request('POST', '/api/wish?player=0', 'key-2', '{"text":"Kuchen"}')[0]);
        self::assertSame([false, false], json_decode($this->request('GET', '/api/state', 'key-2')[1], true)['book']['wished']);
        self::assertSame(200, $this->request('POST', '/api/wish?player=1', 'key-2', '{"text":"Kuchen"}')[0]);
    }

    public function testSavesTextsForTheBook(): void
    {
        [$status, $body] = $this->request('POST', '/api/evenings/1/question', 'key-1', '{"text":"Na?"}');
        self::assertSame([200, ['Na?', null]], [$status, json_decode($body, true)['book']['evenings'][0]['questions']]);
        self::assertSame(422, $this->request('POST', '/api/wish', 'key-1', '{}')[0]);
    }

    /** @return array{int, string, string} status, body and headers */
    private function request(string $method, string $path, string $key = '', string $body = '', string $type = 'application/json'): array
    {
        $answer = file_get_contents('http://'.self::HOST.$path, context: stream_context_create(['http' => [
            'method' => $method,
            'header' => ["Cookie: schluessel=$key", "Content-Type: $type"],
            'content' => $body,
            'ignore_errors' => true,
            'follow_location' => 0,
        ]]));
        $headers = http_get_last_response_headers();

        return [(int) explode(' ', $headers[0])[1], $answer, implode("\n", $headers)];
    }
}
