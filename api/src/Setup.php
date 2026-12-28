<?php

declare(strict_types=1);

namespace Eulenpost;

/**
 * What the page `/setup` decides: who plays for which house, the letter, and the evenings with their questions.
 * The first player is the one who has set up the game. The defaults come from the page, see `src/plan.ts`.
 */
final readonly class Setup
{
    /** Named after the gems in their hourglass, as in `src/houses.ts`. */
    private const array HOUSES = ['rubies', 'ambers', 'sapphires', 'emeralds'];

    public function __construct(private Store $store)
    {
    }

    /**
     * @param int|null $player who asks, null for a stranger
     *
     * @return array{players: list<array{name: string, house: string, key: string}>, plan: ?array<string, mixed>, tipped: list<int>, started: bool} no players and no plan until the game is set up
     *
     * @throws Refused for everybody but the first player, because the keys open the personal links
     */
    public function stateFor(?int $player): array
    {
        $players = $this->store->players();
        if ($players && 0 !== $player) {
            throw new Refused('setup-done', 403);
        }
        $tipped = array_keys($this->store->tips() + $this->store->solutions());
        $written = array_diff(array_keys($this->store->texts() + $this->store->photos()), [Store::NO_EVENING]);

        return ['players' => $players, 'plan' => $this->store->plan(), 'tipped' => $tipped, 'started' => $tipped || $written];
    }

    /** Sets up the game, or changes it later. The personal links stay the same. */
    public function save(?int $player, mixed $entries): void
    {
        $this->store->exclusively(function () use ($player, $entries): void {
            $before = $this->stateFor($player);
            $players = self::players($entries['players'] ?? null, $before['players']);
            // Which languages there are, only the page knows, see `src/text.ts`.
            $language = $entries['plan']['language'] ?? null;
            if (!\is_string($language) || 1 !== preg_match('/^[a-z]{2}$/D', $language)) {
                throw new Refused('setup-language', 422);
            }
            $letter = [
                'greeting' => self::text($entries['plan']['letter']['greeting'] ?? null, 60, 'setup-greeting'),
                'text' => self::text($entries['plan']['letter']['text'] ?? null, 600, 'setup-text'),
                'signature' => self::text($entries['plan']['letter']['signature'] ?? null, 40, 'setup-signature'),
            ];
            $evenings = self::evenings($entries['plan']['evenings'] ?? null);

            // Tips, texts and photos belong to the number of an evening, and the last one counts twice.
            $old = $before['plan']['evenings'] ?? [];
            if ($before['started'] && \count($evenings) !== \count($old)) {
                throw new Refused('setup-count-fixed');
            }
            foreach ($before['tipped'] as $number) {
                if ($evenings[$number - 1]['questions'] !== $old[$number - 1]['questions']) {
                    throw new Refused('setup-questions-fixed', values: ['evening' => $number]);
                }
            }
            foreach ($evenings as $i => ['questions' => $questions]) {
                $evenings[$i]['questions'] = self::renew($questions, $old[$i]['questions'] ?? []);
            }
            $this->store->savePlayers($players);
            $this->store->savePlan(['language' => $language, 'letter' => $letter, 'evenings' => $evenings]);
        });
    }

    /**
     * @param list<array{name: string, house: string, key: string}> $players as saved before
     *
     * @return list<array{name: string, house: string, key: string}>
     */
    private static function players(mixed $entries, array $players): array
    {
        foreach ([0, 1] as $who) {
            $house = $entries[$who]['house'] ?? null;
            if (!\in_array($house, self::HOUSES, true)) {
                throw new Refused('setup-house', 422);
            }
            $players[$who] = [
                'name' => self::text($entries[$who]['name'] ?? null, 20, 'setup-name'),
                'house' => $house,
                'key' => $players[$who]['key'] ?? bin2hex(random_bytes(8)),
            ];
        }
        if ($players[0]['house'] === $players[1]['house']) {
            throw new Refused('setup-same-house', 422);
        }

        return $players;
    }

    /** @return list<array{start: string, episodes: int, questions: list<array{id: string, text: string, options: list<string>}>}> */
    private static function evenings(mixed $entries): array
    {
        $evenings = [];
        $last = '';
        foreach (self::items($entries, 2, 8, 'setup-evenings') as $i => $entry) {
            $which = ['evening' => $i + 1];
            // The time on the clock at home. No time zone, because every device shows it as it is.
            $start = $entry['start'] ?? null;
            $date = \is_string($start) ? \DateTimeImmutable::createFromFormat('Y-m-d\TH:i', $start) : false;
            if (!$date || $date->format('Y-m-d\TH:i') !== $start) {
                throw new Refused('setup-start', 422, $which);
            }
            if ($start <= $last) {
                throw new Refused('setup-order', 422, $which);
            }
            $last = $start;
            $episodes = $entry['episodes'] ?? null;
            if (!\is_int($episodes) || $episodes < 1 || $episodes > 4) {
                throw new Refused('setup-episodes', 422, $which);
            }
            $questions = [];
            foreach (self::items($entry['questions'] ?? null, 1, 6, 'setup-questions', $which) as $j => $question) {
                $which['number'] = $j + 1;
                $options = array_map(
                    static fn (mixed $option) => self::text($option, 60, 'setup-answer', $which),
                    self::items($question['options'] ?? null, 2, 6, 'setup-answers', $which),
                );
                if (array_unique($options) !== $options) {
                    throw new Refused('setup-same-answer', 422, $which);
                }
                $id = $question['id'] ?? self::newId();
                // Starts with a letter, because PHP turns the key "1" of an array into a number.
                if (!\is_string($id) || 1 !== preg_match('/^[a-z][a-z0-9-]{0,39}$/D', $id) || isset($questions[$id])) {
                    throw new Refused('setup-broken-question', 422, $which);
                }
                $questions[$id] = ['id' => $id, 'text' => self::text($question['text'] ?? null, 120, 'setup-question', $which), 'options' => $options];
            }
            $evenings[] = ['start' => $start, 'episodes' => $episodes, 'questions' => array_values($questions)];
        }

        return $evenings;
    }

    /**
     * A changed question gets a new id. Otherwise an answer to the old one, from a sheet that is still open, would count for the new one.
     *
     * @param list<array<string, mixed>> $questions
     * @param list<array<string, mixed>> $before
     *
     * @return list<array<string, mixed>>
     */
    private static function renew(array $questions, array $before): array
    {
        $known = array_column($before, null, 'id');

        return array_map(
            static fn (array $question) => ($known[$question['id']] ?? $question) === $question ? $question : ['id' => self::newId()] + $question,
            $questions,
        );
    }

    private static function newId(): string
    {
        return 'q'.bin2hex(random_bytes(4));
    }

    /**
     * @param array<string, int> $which evening and question
     *
     * @return list<mixed>
     */
    private static function items(mixed $list, int $fewest, int $most, string $reason, array $which = []): array
    {
        if (!\is_array($list) || !array_is_list($list) || \count($list) < $fewest || \count($list) > $most) {
            throw new Refused($reason, 422, $which + ['fewest' => $fewest, 'most' => $most]);
        }

        return $list;
    }

    /** @param array<string, int> $which evening and question */
    private static function text(mixed $text, int $longest, string $reason, array $which = []): string
    {
        $text = \is_string($text) ? mb_trim($text) : '';
        if ('' === $text || mb_strlen($text) > $longest) {
            throw new Refused($reason, 422, $which + ['most' => $longest]);
        }

        return $text;
    }
}
