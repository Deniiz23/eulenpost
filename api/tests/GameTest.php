<?php

declare(strict_types=1);

namespace Eulenpost\Tests;

use Eulenpost\Evening;
use Eulenpost\Game;
use Eulenpost\Refused;
use Eulenpost\Store;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

final class GameTest extends TestCase
{
    private const string BEFORE = '2030-06-01T19:59:59+02:00';
    private const string MUCH_LATER = '2031-01-01T00:00:00+01:00';

    /** @var array<int, Evening> */
    private array $evenings;
    private Store $store;

    protected function setUp(): void
    {
        $this->evenings = Evening::load(__DIR__.'/evenings.json');
        $this->store = new Store(':memory:');
    }

    public function testTipsStayHiddenUntilBothHaveSubmitted(): void
    {
        $game = $this->at(self::BEFORE);
        $game->submitTips(0, 1, $this->answers(0));

        $own = $game->stateFor(0)['evenings'][0];
        $other = $game->stateFor(1)['evenings'][0];
        self::assertSame([$this->answers(0), null], $own['tips']);
        self::assertSame([null, null], $other['tips']);
        self::assertSame([true, false], $other['submitted']);
        self::assertFalse($other['closed']);

        $game->submitTips(1, 1, $this->answers(1));
        self::assertSame([$this->answers(0), $this->answers(1)], $game->stateFor(0)['evenings'][0]['tips']);
    }

    public function testTipsCanChangeOnlyWhileTheOtherOnesAreMissing(): void
    {
        $game = $this->at(self::BEFORE);
        $game->submitTips(0, 1, $this->answers(0));
        $game->submitTips(0, 1, $this->answers(1));
        self::assertSame($this->answers(1), $game->stateFor(0)['evenings'][0]['tips'][0]);

        $game->submitTips(1, 1, $this->answers(0));
        $this->expectExceptionObject(new Refused('Die Tipps für diesen Abend sind schon versiegelt.'));
        $game->submitTips(0, 1, $this->answers(0));
    }

    public function testTheClockNeverLocksTheTips(): void
    {
        $this->at(self::MUCH_LATER)->submitTips(0, 1, $this->answers(0));

        $game = $this->at(self::MUCH_LATER);
        self::assertSame([null, null], $game->stateFor(1)['evenings'][0]['tips']);
        $game->submitTips(1, 1, $this->answers(1));
        self::assertSame([$this->answers(0), $this->answers(1)], $game->stateFor(1)['evenings'][0]['tips']);
    }

    public function testTheSolutionHasToWaitForBothTips(): void
    {
        $game = $this->at(self::MUCH_LATER);
        $game->submitTips(0, 1, $this->answers(0));
        try {
            $game->enterSolution(1, $this->answers(0));
            self::fail('One player has not tipped yet.');
        } catch (Refused $refused) {
            self::assertSame('Erst müssen beide getippt haben.', $refused->getMessage());
        }

        $game->submitTips(1, 1, $this->answers(1));
        $game->enterSolution(1, $this->answers(0));
        self::assertSame($this->answers(0), $game->stateFor(1)['evenings'][0]['solution']);
    }

    public function testEveryHitIsWorthTenPoints(): void
    {
        $game = $this->at(self::BEFORE);
        $game->submitTips(0, 1, $this->answers(0));
        $game->submitTips(1, 1, ['colour' => 'Rot'] + $this->answers(1));
        self::assertSame([0, 0], $game->stateFor(0)['points']);

        $game->enterSolution(1, $this->answers(0));
        self::assertSame([30, 10], $game->stateFor(0)['points']);

        // A corrected solution replaces the old one instead of adding to it.
        $game->enterSolution(1, $this->answers(1));
        self::assertSame([0, 20], $game->stateFor(0)['points']);
    }

    public function testAnEveningMayBeWorthMore(): void
    {
        $game = $this->at(self::BEFORE);
        $game->submitTips(0, 2, ['end' => 'Gut']);
        $game->submitTips(1, 2, ['end' => 'Schlecht']);
        $game->enterSolution(2, ['end' => 'Gut']);
        self::assertSame([20, 0], $game->stateFor(0)['points']);
    }

    public function testOnlyTheFinaleCountsTwice(): void
    {
        $worth = array_map(static fn (Evening $evening) => $evening->worth, Evening::load(__DIR__.'/../../config/evenings.json'));
        self::assertSame([10, 10, 10, 10, 10, 10, 20], array_values($worth));
    }

    #[DataProvider('invalidAnswers')]
    public function testRefusesAnswersThatDoNotFit(mixed $answers): void
    {
        $this->expectException(Refused::class);
        $this->at(self::BEFORE)->submitTips(0, 1, $answers);
    }

    /** @return iterable<string, array{mixed}> */
    public static function invalidAnswers(): iterable
    {
        $valid = ['colour' => 'Rot', 'owl' => 'Nein', 'who' => 'Niemand'];
        yield 'nothing' => [null];
        yield 'a question missing' => [array_slice($valid, 0, 2)];
        yield 'an unknown option' => [['owl' => 'Vielleicht'] + $valid];
        yield 'an unknown question' => [$valid + ['extra' => 'Ja']];
        yield 'a list as answer' => [['owl' => ['Nein']] + $valid];
    }

    public function testEveryEveningHasFourQuestionsWithRealChoices(): void
    {
        $evenings = Evening::load(__DIR__.'/../../config/evenings.json');
        self::assertCount(7, $evenings);
        foreach ($evenings as $evening) {
            self::assertCount(4, $evening->options);
            foreach ($evening->options as $options) {
                self::assertGreaterThanOrEqual(2, \count(array_unique($options)));
                self::assertSame(array_unique($options), $options);
            }
        }
    }

    public function testRemembersTheAcceptance(): void
    {
        $game = $this->at(self::BEFORE);
        self::assertFalse($game->stateFor(1)['accepted']);
        $game->accept(1);
        $game->accept(1);
        self::assertTrue($game->stateFor(1)['accepted']);
        self::assertFalse($game->stateFor(0)['accepted']);
    }

    private function at(string $time): Game
    {
        return new Game($this->evenings, ['Erste', 'Zweite'], $this->store, new \DateTimeImmutable($time));
    }

    /** @return array<string, string> the same option for every question of the first evening */
    private function answers(int $option): array
    {
        return array_map(static fn (array $options) => $options[$option], $this->evenings[1]->options);
    }
}
