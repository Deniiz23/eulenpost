<?php

declare(strict_types=1);

namespace Eulenpost\Tests;

use Eulenpost\Book;
use Eulenpost\Evening;
use Eulenpost\Game;
use Eulenpost\Refused;
use Eulenpost\Store;
use PHPUnit\Framework\TestCase;

final class BookTest extends TestCase
{
    /** The shortest bytes that getimagesizefromstring() accepts as a JPEG: the start marker and a frame header. */
    public const string JPEG = "\xFF\xD8\xFF\xC0\x00\x11\x08\x00\x01\x00\x01\x03\x01\x11\x00\x02\x11\x00\x03\x11\x00\xFF\xD9";

    private Game $game;
    private Book $book;

    protected function setUp(): void
    {
        $store = new Store(':memory:');
        $now = new \DateTimeImmutable();
        $this->game = new Game(Evening::load(__DIR__.'/evenings.json'), ['Erste', 'Zweite'], $store, $now);
        $this->book = new Book($this->game, $store, $now);
    }

    public function testMemoriesStaySealedUntilTheCupIsAwarded(): void
    {
        $this->book->write(0, 1, 'sentence', ' Popcorn überall. ');
        $this->book->paste(0, 1, self::JPEG);
        self::assertSame(['Popcorn überall.', null], $this->book->stateFor(0)['evenings'][0]['sentences']);
        self::assertSame(self::JPEG, $this->book->photo(0, 1, 0));

        $sealed = $this->book->stateFor(1)['evenings'][0];
        self::assertSame([[true, false], [null, null], [null, null]], [$sealed['written'], $sealed['sentences'], $sealed['photos']]);
        try {
            $this->book->photo(1, 1, 0);
            self::fail('The photo is still sealed.');
        } catch (Refused $refused) {
            self::assertSame(404, $refused->status);
        }

        $this->finish('Gut');
        self::assertSame(['Popcorn überall.', null], $this->book->stateFor(1)['evenings'][0]['sentences']);
        self::assertSame(self::JPEG, $this->book->photo(1, 1, 0));
    }

    public function testOnlyTheWinnersWishIsRevealed(): void
    {
        $this->book->wish(0, 'Frühstück im Bett');
        $this->book->wish(1, 'Ein Tag ohne Handy');
        self::assertSame(['wished' => [true, true], 'wishes' => [null, 'Ein Tag ohne Handy']], array_slice($this->book->stateFor(1), 1));

        $this->finish('Gut');
        self::assertSame(['Frühstück im Bett', null], $this->book->stateFor(0)['wishes']);
        self::assertSame(['Frühstück im Bett', 'Ein Tag ohne Handy'], $this->book->stateFor(1)['wishes']);
        $this->expectExceptionObject(new Refused('Das Spiel ist entschieden, die Wünsche stehen fest.'));
        $this->book->wish(1, 'Doch lieber Kuchen');
    }

    public function testNobodyWinsWhileAnEveningWithTipsIsUnsolved(): void
    {
        $this->game->submitTips(0, 1, ['colour' => 'Rot', 'owl' => 'Ja', 'who' => 'Niemand']);
        $this->finish('Gut');
        self::assertSame([], $this->game->winners());
    }

    public function testAnAnsweredQuestionCannotChange(): void
    {
        try {
            $this->book->write(1, 1, 'answer', 'Ja');
            self::fail('Nobody has asked.');
        } catch (Refused $refused) {
            self::assertSame('Diese Frage gibt es nicht mehr.', $refused->getMessage());
        }
        $this->book->write(0, 1, 'question', 'Weinst du?');
        $this->book->write(0, 1, 'question', 'Lachst du?');
        try {
            $this->book->write(1, 1, 'answer', 'Nie', 'Weinst du?');
            self::fail('The answer belongs to an older question.');
        } catch (Refused $refused) {
            self::assertSame(409, $refused->status);
        }
        $this->book->write(1, 1, 'answer', 'Immer', 'Lachst du?');
        $evening = $this->book->stateFor(0)['evenings'][0];
        self::assertSame([['Lachst du?', null], [null, 'Immer']], [$evening['questions'], $evening['answers']]);

        $this->expectExceptionObject(new Refused('Auf diese Frage gibt es schon eine Antwort.'));
        $this->book->write(0, 1, 'question', 'Oder doch?');
    }

    public function testEmptyTextsAndPhotosRemoveTheOldOnes(): void
    {
        $this->book->write(0, 1, 'sentence', 'Hallo');
        $this->book->paste(0, 1, self::JPEG);
        $this->book->write(0, 1, 'sentence', '  ');
        $this->book->paste(0, 1, '');
        self::assertSame([false, false], $this->book->stateFor(0)['evenings'][0]['written']);
    }

    public function testRefusesInvalidTextsAndPhotos(): void
    {
        $attempts = [
            422 => fn () => $this->book->write(0, 1, 'sentence', str_repeat('ü', 281)),
            404 => fn () => $this->book->write(0, 9, 'sentence', 'Hallo'),
            413 => fn () => $this->book->paste(0, 1, self::JPEG.str_repeat('x', 2_000_000)),
        ];
        $attempts['not a photo'] = fn () => $this->book->paste(0, 1, '<script>');
        $attempts['not a text'] = fn () => $this->book->wish(0, ['Hallo']);
        foreach ($attempts as $status => $attempt) {
            try {
                $attempt();
                self::fail("Expected a refusal: $status");
            } catch (Refused $refused) {
                self::assertSame(\is_int($status) ? $status : 422, $refused->status);
            }
        }
        $this->book->write(0, 1, 'sentence', str_repeat('ü', 280));
    }

    /** The first player wins with "Gut". */
    private function finish(string $end): void
    {
        $this->game->submitTips(0, 2, ['end' => 'Gut']);
        $this->game->submitTips(1, 2, ['end' => 'Schlecht']);
        $this->game->enterSolution(2, ['end' => $end]);
    }
}
