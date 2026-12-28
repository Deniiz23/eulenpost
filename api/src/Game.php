<?php

declare(strict_types=1);

namespace Eulenpost;

/** The rules: who may see and change which tips when, and what they are worth. */
final readonly class Game
{
    /**
     * @param array<int, Evening> $evenings by number
     * @param list<string>        $names    of the two players
     */
    public function __construct(public array $evenings, private array $names, private Store $store, private \DateTimeImmutable $now)
    {
    }

    /** @return array<string, mixed> everything this player may know */
    public function stateFor(int $player): array
    {
        $tips = $this->store->tips();
        $solutions = $this->store->solutions();
        $points = array_fill_keys(array_keys($this->names), 0);
        $evenings = [];
        foreach ($this->evenings as $number => $evening) {
            $solution = $solutions[$number] ?? null;
            $revealed = $this->isClosed($number, $tips);
            $row = ['closed' => $revealed, 'solution' => $solution, 'tips' => [], 'submitted' => []];
            foreach ($points as $who => $sum) {
                $answers = $tips[$number][$who] ?? null;
                $row['submitted'][] = null !== $answers;
                $row['tips'][] = $revealed || $who === $player ? $answers : null;
                $points[$who] = $sum + $evening->worth * self::hits($answers ?? [], $solution ?? []);
            }
            $evenings[] = $row;
        }

        return ['me' => $player, 'names' => $this->names, 'accepted' => $this->store->hasAccepted($player), 'points' => $points, 'evenings' => $evenings];
    }

    public function submitTips(int $player, int $number, mixed $answers): void
    {
        $answers = $this->evening($number)->check($answers);
        $this->store->exclusively(function () use ($player, $number, $answers): void {
            if ($this->isClosed($number, $this->store->tips())) {
                throw new Refused('Die Tipps für diesen Abend sind schon versiegelt.');
            }
            $this->store->saveTips($number, $player, $answers, $this->now);
        });
    }

    public function enterSolution(int $number, mixed $answers): void
    {
        $evening = $this->evening($number);
        // Otherwise the solution would give the missing tips away.
        if (!$this->isClosed($number, $this->store->tips())) {
            throw new Refused('Erst müssen beide getippt haben.');
        }
        $this->store->saveSolution($number, $evening->check($answers), $this->now);
    }

    public function accept(int $player): void
    {
        $this->store->saveAcceptance($player, $this->now);
    }

    /** @return list<int> the players who get the cup, none until every evening with tips and the finale are solved */
    public function winners(): array
    {
        ['evenings' => $evenings, 'points' => $points] = $this->stateFor(0);
        $isPending = static fn (array $evening) => null === $evening['solution'] && \in_array(true, $evening['submitted'], true);
        if (null === $evenings[array_key_last($evenings)]['solution'] || array_any($evenings, $isPending)) {
            return [];
        }

        return array_keys($points, max($points), true);
    }

    public function evening(int $number): Evening
    {
        return $this->evenings[$number] ?? throw new Refused('Diesen Abend gibt es nicht.', 404);
    }

    /**
     * @param array<string, string> $tips
     * @param array<string, string> $solution
     */
    private static function hits(array $tips, array $solution): int
    {
        return \count(array_intersect_assoc($tips, $solution));
    }

    /**
     * Both have sealed their tips. From here on nobody can change them, so both may see everything.
     * The clock plays no part, because nobody knows when the two really start to watch.
     *
     * @param array<int, array<int, array<string, string>>> $tips
     */
    private function isClosed(int $number, array $tips): bool
    {
        return \count($tips[$number] ?? []) === \count($this->names);
    }
}
