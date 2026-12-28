<?php

declare(strict_types=1);

namespace Eulenpost;

/**
 * The book of the evenings: for each evening both players can write a sentence, add a photo and ask each other a question.
 * The other player's sentences and photos stay hidden until the cup is awarded. Of the wishes only the winner's is revealed.
 */
final readonly class Book
{
    private const int LONGEST_TEXT = 280;
    private const int LARGEST_PHOTO = 2_000_000;

    public function __construct(private Game $game, private Store $store, private \DateTimeImmutable $now)
    {
    }

    /**
     * Lists hold one entry per player. Null means empty or still hidden from this player.
     *
     * @return array<string, mixed>
     */
    public function stateFor(int $player): array
    {
        $texts = $this->store->texts();
        $photos = $this->store->photos();
        $winners = $this->game->winners();
        $evenings = [];
        foreach ($this->game->evenings as $number => $_) {
            $row = [];
            foreach ([0, 1] as $who) {
                $text = $texts[$number][$who] ?? [];
                $photo = $photos[$number][$who] ?? null;
                $isOpen = $who === $player || $winners;
                $row['written'][] = isset($text['sentence']) || null !== $photo;
                $row['sentences'][] = $isOpen ? $text['sentence'] ?? null : null;
                $row['photos'][] = $isOpen ? $photo : null;
                $row['questions'][] = $text['question'] ?? null;
                $row['answers'][] = $text['answer'] ?? null;
            }
            $evenings[] = $row;
        }
        $wishes = array_map(static fn (int $who) => $texts[Store::NO_EVENING][$who]['wish'] ?? null, [0, 1]);

        return [
            'evenings' => $evenings,
            'wished' => array_map(static fn (?string $wish) => null !== $wish, $wishes),
            // The loser's wish is never revealed.
            'wishes' => array_map(static fn (?string $wish, int $who) => $who === $player || \in_array($who, $winners, true) ? $wish : null, $wishes, [0, 1]),
        ];
    }

    /**
     * An empty text removes the old one.
     *
     * @param mixed $question the text of the question an answer belongs to, otherwise null
     */
    public function write(int $player, int $number, string $kind, mixed $text, mixed $question = null): void
    {
        $this->game->evening($number);
        $text = self::check($text);
        $this->store->exclusively(function () use ($player, $number, $kind, $text, $question): void {
            $other = $this->store->texts()[$number][1 - $player] ?? [];
            if ('question' === $kind && isset($other['answer'])) {
                throw new Refused('Auf diese Frage gibt es schon eine Antwort.');
            }
            if ('answer' === $kind && !isset($other['question'])) {
                throw new Refused('Diese Frage gibt es nicht mehr.');
            }
            if ('answer' === $kind && $other['question'] !== $question) {
                throw new Refused('Die Frage hat sich geändert. Schließ das Buch und schlag es neu auf.');
            }
            $this->store->saveText($number, $player, $kind, $text, $this->now);
        });
    }

    public function wish(int $player, mixed $text): void
    {
        $text = self::check($text);
        $this->store->exclusively(function () use ($player, $text): void {
            if ($this->game->winners()) {
                throw new Refused('Das Spiel ist entschieden, die Wünsche stehen fest.');
            }
            $this->store->saveText(Store::NO_EVENING, $player, 'wish', $text, $this->now);
        });
    }

    /** An empty image removes the old one. */
    public function paste(int $player, int $number, string $image): void
    {
        $this->game->evening($number);
        if (\strlen($image) > self::LARGEST_PHOTO) {
            throw new Refused('Dieses Foto ist zu groß.', 413);
        }
        if ('' !== $image && \IMAGETYPE_JPEG !== (@getimagesizefromstring($image)[2] ?? null)) {
            throw new Refused('Dieses Foto lässt sich nicht einkleben.', 422);
        }
        $this->store->savePhoto($number, $player, $image, $this->now);
    }

    public function photo(int $player, int $number, int $who): string
    {
        $isOpen = $who === $player || $this->game->winners();

        return ($isOpen ? $this->store->photo($number, $who) : null) ?? throw new Refused('Hier klebt kein Foto.', 404);
    }

    private static function check(mixed $text): string
    {
        if (!\is_string($text)) {
            throw new Refused('Hier fehlt der Text.', 422);
        }
        $text = trim($text);
        if (mb_strlen($text) > self::LONGEST_TEXT) {
            throw new Refused('Das ist zu lang für diese Seite.', 422);
        }

        return $text;
    }
}
