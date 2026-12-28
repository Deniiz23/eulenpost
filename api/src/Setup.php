<?php

declare(strict_types=1);

namespace Eulenpost;

/**
 * What the page `/einrichten` decides: who plays for which house, the letter, and the evenings with their questions.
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
            throw new Refused('Das Spiel ist schon eingerichtet. Ändern kann es nur, wer es angelegt hat.', 403);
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
            $letter = [
                'greeting' => self::text($entries['plan']['letter']['greeting'] ?? null, 60, 'Die Anrede'),
                'text' => self::text($entries['plan']['letter']['text'] ?? null, 600, 'Der Text im Brief'),
                'signature' => self::text($entries['plan']['letter']['signature'] ?? null, 40, 'Die Unterschrift'),
            ];
            $evenings = self::evenings($entries['plan']['evenings'] ?? null);

            // Tips, texts and photos belong to the number of an evening, and the last one counts twice.
            $old = $before['plan']['evenings'] ?? [];
            if ($before['started'] && \count($evenings) !== \count($old)) {
                throw new Refused('Ihr habt schon angefangen, die Zahl der Abende steht fest.');
            }
            foreach ($before['tipped'] as $number) {
                if ($evenings[$number - 1]['questions'] !== $old[$number - 1]['questions']) {
                    throw new Refused("Für Abend $number gibt es schon Tipps, seine Fragen stehen fest.");
                }
            }
            foreach ($evenings as $i => ['questions' => $questions]) {
                $evenings[$i]['questions'] = self::renew($questions, $old[$i]['questions'] ?? []);
            }
            $this->store->savePlayers($players);
            $this->store->savePlan(['letter' => $letter, 'evenings' => $evenings]);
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
                throw new Refused('Dieses Haus gibt es nicht.', 422);
            }
            $players[$who] = [
                'name' => self::text($entries[$who]['name'] ?? null, 20, 'Jeder Name'),
                'house' => $house,
                'key' => $players[$who]['key'] ?? bin2hex(random_bytes(8)),
            ];
        }
        if ($players[0]['house'] === $players[1]['house']) {
            throw new Refused('Wählt zwei verschiedene Häuser.', 422);
        }

        return $players;
    }

    /** @return list<array{start: string, episodes: int, questions: list<array{id: string, text: string, options: list<string>}>}> */
    private static function evenings(mixed $entries): array
    {
        $evenings = [];
        $last = '';
        foreach (self::items($entries, 2, 8, 'Es müssen 2 bis 8 Abende sein.') as $i => $entry) {
            $name = 'Abend '.($i + 1);
            // The time on the clock at home. No time zone, because every device shows it as it is.
            $start = $entry['start'] ?? null;
            $date = \is_string($start) ? \DateTimeImmutable::createFromFormat('Y-m-d\TH:i', $start) : false;
            if (!$date || $date->format('Y-m-d\TH:i') !== $start) {
                throw new Refused("$name braucht Tag und Uhrzeit.", 422);
            }
            if ($start <= $last) {
                throw new Refused("$name muss nach dem Abend davor liegen.", 422);
            }
            $last = $start;
            $episodes = $entry['episodes'] ?? null;
            if (!\is_int($episodes) || $episodes < 1 || $episodes > 4) {
                throw new Refused("$name braucht 1 bis 4 Folgen.", 422);
            }
            $questions = [];
            foreach (self::items($entry['questions'] ?? null, 1, 6, "$name braucht 1 bis 6 Fragen.") as $question) {
                $options = array_map(
                    static fn (mixed $option) => self::text($option, 60, "$name: Jede Antwort"),
                    self::items($question['options'] ?? null, 2, 6, "$name: Jede Frage braucht 2 bis 6 Antworten."),
                );
                if (array_unique($options) !== $options) {
                    throw new Refused("$name: Eine Frage hat zweimal dieselbe Antwort.", 422);
                }
                $id = $question['id'] ?? self::newId();
                // Starts with a letter, because PHP turns the key "1" of an array into a number.
                if (!\is_string($id) || 1 !== preg_match('/^[a-z][a-z0-9-]{0,39}$/D', $id) || isset($questions[$id])) {
                    throw new Refused("$name: Eine Frage passt nicht.", 422);
                }
                $questions[$id] = ['id' => $id, 'text' => self::text($question['text'] ?? null, 120, "$name: Jede Frage"), 'options' => $options];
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

    /** @return list<mixed> */
    private static function items(mixed $list, int $fewest, int $most, string $otherwise): array
    {
        if (!\is_array($list) || !array_is_list($list) || \count($list) < $fewest || \count($list) > $most) {
            throw new Refused($otherwise, 422);
        }

        return $list;
    }

    private static function text(mixed $text, int $longest, string $name): string
    {
        $text = \is_string($text) ? mb_trim($text) : '';
        if ('' === $text || mb_strlen($text) > $longest) {
            throw new Refused("$name braucht 1 bis $longest Zeichen.", 422);
        }

        return $text;
    }
}
