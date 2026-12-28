<?php

declare(strict_types=1);

namespace Eulenpost\Tests;

use Eulenpost\Book;
use Eulenpost\Evening;
use Eulenpost\Game;
use Eulenpost\Refused;
use Eulenpost\Setup;
use Eulenpost\Store;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

final class SetupTest extends TestCase
{
    private Store $store;
    private Setup $setup;

    protected function setUp(): void
    {
        $this->store = new Store(':memory:');
        $this->setup = new Setup($this->store);
    }

    /** @return list<array<string, mixed>> */
    public static function evenings(): array
    {
        return json_decode((string) file_get_contents(__DIR__.'/evenings.json'), true, flags: \JSON_THROW_ON_ERROR);
    }

    /** @return array<string, mixed> what the page sends, with changes at paths like `plan.evenings.0.start` */
    public static function entries(array $changes = []): array
    {
        $entries = [
            'players' => [['name' => ' Clara ', 'house' => 'rubies'], ['name' => 'Moritz', 'house' => 'emeralds']],
            'plan' => ['language' => 'de', 'letter' => ['greeting' => 'Hallo {gast},', 'text' => "Komm vorbei.\nBring Kekse mit.", 'signature' => '{ich}'], 'evenings' => self::evenings()],
        ];
        foreach ($changes as $path => $value) {
            $place = &$entries;
            foreach (explode('.', $path) as $key) {
                $place = &$place[$key];
            }
            $place = $value;
            unset($place);
        }

        return $entries;
    }

    public function testAnybodySetsUpTheGameButOnlyOnce(): void
    {
        self::assertSame(['players' => [], 'plan' => null, 'tipped' => [], 'started' => false], $this->setup->stateFor(null));
        $this->setup->save(null, self::entries());
        $state = $this->setup->stateFor(0);
        self::assertSame(['Clara', 'Moritz'], array_column($state['players'], 'name'));
        self::assertSame(self::entries()['plan'], $state['plan']);

        $this->expectExceptionObject(new Refused('setup-done', 403));
        $this->setup->save(null, self::entries());
    }

    public function testTheGuestDoesNotSeeTheKeys(): void
    {
        $this->setup->save(null, self::entries());
        $this->expectException(Refused::class);
        $this->setup->stateFor(1);
    }

    public function testAChangeKeepsTheLinks(): void
    {
        $this->setup->save(null, self::entries());
        $before = $this->setup->stateFor(0)['players'];
        self::assertNotSame($before[0]['key'], $before[1]['key']);

        $this->setup->save(0, self::entries(['players.0' => ['name' => 'Clärchen', 'house' => 'ambers']]));
        $after = $this->setup->stateFor(0)['players'];
        self::assertSame(array_column($before, 'key'), array_column($after, 'key'));
        self::assertSame(['Clärchen', 'ambers'], [$after[0]['name'], $after[0]['house']]);
    }

    public function testANewQuestionGetsAnId(): void
    {
        $this->setup->save(null, self::entries(['plan.evenings.1.questions.1' => ['text' => 'Noch eine?', 'options' => ['Ja', 'Nein']]]));
        $ids = array_column($this->setup->stateFor(0)['plan']['evenings'][1]['questions'], 'id');
        self::assertSame('end', $ids[0]);
        self::assertMatchesRegularExpression('/^q[0-9a-f]{8}$/', $ids[1]);
    }

    public function testAnAnswerToAChangedQuestionDoesNotCountForTheNewOne(): void
    {
        $this->setup->save(null, self::entries());
        $this->setup->save(0, self::entries(['plan.evenings.0.questions.1.text' => 'Bleibt die Eule weg?']));
        $questions = $this->store->plan()['evenings'][0]['questions'];
        self::assertSame(['colour', 'who'], [$questions[0]['id'], $questions[2]['id']]);
        self::assertNotSame('owl', $questions[1]['id']);

        $game = new Game(Evening::all($this->store->plan()['evenings']), ['Clara', 'Moritz'], $this->store, new \DateTimeImmutable());
        $this->expectException(Refused::class);
        $game->submitTips(1, 1, ['colour' => 'Rot', 'owl' => 'Ja', 'who' => '{ich}']);
    }

    public function testTipsFixTheQuestionsOfTheirEveningAndTheNumberOfEvenings(): void
    {
        $this->setup->save(null, self::entries());
        $game = new Game(Evening::all(self::evenings()), ['Clara', 'Moritz'], $this->store, new \DateTimeImmutable());
        $game->submitTips(1, 1, ['colour' => 'Rot', 'owl' => 'Ja', 'who' => '{ich}']);
        self::assertSame([[1], true], array_values(\array_slice($this->setup->stateFor(0), 2)));

        // The date and the other evening stay open.
        $this->setup->save(0, self::entries(['plan.evenings.0.start' => '2030-06-02T19:30', 'plan.evenings.1.questions.0.text' => 'Und das Ende?']));
        self::assertSame('Und das Ende?', $this->store->plan()['evenings'][1]['questions'][0]['text']);

        $this->assertRefused('setup-questions-fixed', 0, self::entries(['plan.evenings.0.questions.0.options.0' => 'Rosa']));
        $third = ['start' => '2030-07-01T20:00'] + self::evenings()[1];
        $this->assertRefused('setup-count-fixed', 0, self::entries(['plan.evenings.2' => $third]));
    }

    public function testTheBookFixesOnlyTheNumberOfEvenings(): void
    {
        $this->setup->save(null, self::entries());
        $now = new \DateTimeImmutable();
        $book = new Book(new Game(Evening::all(self::evenings()), ['Clara', 'Moritz'], $this->store, $now), $this->store, $now);
        $book->wish(0, 'Frühstück im Bett');
        self::assertFalse($this->setup->stateFor(0)['started']);
        $book->write(0, 2, 'sentence', 'Schön war es.');
        self::assertSame([[], true], array_values(\array_slice($this->setup->stateFor(0), 2)));
    }

    #[DataProvider('mistakes')]
    public function testMistakesAreRefused(mixed $entries): void
    {
        try {
            $this->setup->save(null, $entries);
            self::fail();
        } catch (Refused $refused) {
            self::assertSame(422, $refused->status);
        }
        self::assertSame([[], null], array_values(\array_slice($this->setup->stateFor(null), 0, 2)));
    }

    public static function mistakes(): iterable
    {
        yield 'nothing' => [null];
        yield 'text' => ['Clara'];
        foreach ([
            'one player' => ['players' => [['name' => 'Clara', 'house' => 'rubies']]],
            'no language' => ['plan.language' => null],
            'a language that is a path' => ['plan.language' => '../de'],
            'no name' => ['players.0.name' => '  '],
            'a list as name' => ['players.0.name' => ['Clara']],
            'a long name' => ['players.0.name' => str_repeat('ä', 21)],
            'an unknown house' => ['players.0.house' => 'pearls'],
            'the same house' => ['players.0.house' => 'emeralds'],
            'no plan' => ['plan' => null],
            'an empty letter' => ['plan.letter.text' => "\n"],
            'a long letter' => ['plan.letter.text' => str_repeat('a', 601)],
            'one evening' => ['plan.evenings' => \array_slice(self::evenings(), 0, 1)],
            'nine evenings' => ['plan.evenings' => array_fill(0, 9, self::evenings()[0])],
            'evenings with keys' => ['plan.evenings.x' => self::evenings()[1]],
            'no date' => ['plan.evenings.0.start' => ''],
            'a day that does not exist' => ['plan.evenings.0.start' => '2030-02-30T20:00'],
            'evenings out of order' => ['plan.evenings.0.start' => '2030-06-08T20:00'],
            'no episode' => ['plan.evenings.0.episodes' => 0],
            'half an episode' => ['plan.evenings.0.episodes' => 1.5],
            'no question' => ['plan.evenings.0.questions' => []],
            'an empty question' => ['plan.evenings.0.questions.0.text' => ''],
            'one answer' => ['plan.evenings.0.questions.0.options' => ['Ja']],
            'the same answer twice' => ['plan.evenings.0.questions.0.options' => ['Ja', 'Ja ']],
            'the same question twice' => ['plan.evenings.0.questions.0.id' => 'owl'],
            'a number as id' => ['plan.evenings.0.questions.0.id' => '1'],
        ] as $name => $changes) {
            yield $name => [self::entries($changes)];
        }
    }

    private function assertRefused(string $message, int $player, mixed $entries): void
    {
        try {
            $this->setup->save($player, $entries);
            self::fail();
        } catch (Refused $refused) {
            self::assertSame($message, $refused->getMessage());
        }
    }
}
