<?php

declare(strict_types=1);

namespace Eulenpost;

/** One evening from `config/evenings.json`. */
final readonly class Evening
{
    /**
     * @param array<string, list<string>> $options options by question id
     * @param int                         $worth   points for every hit
     */
    private function __construct(public array $options, public int $worth)
    {
    }

    /** @return array<int, self> by number, the first evening is 1 */
    public static function load(string $file): array
    {
        $evenings = [];
        foreach (json_decode((string) file_get_contents($file), true, flags: \JSON_THROW_ON_ERROR) as $i => $evening) {
            $evenings[$i + 1] = new self(array_column($evening['questions'], 'options', 'id'), $evening['worth'] ?? 10);
        }

        return $evenings;
    }

    /**
     * @return array<string, string> the answers in the order of the questions
     *
     * @throws Refused unless there is exactly one valid answer to every question
     */
    public function check(mixed $answers): array
    {
        if (!\is_array($answers) || array_diff_key($answers, $this->options)) {
            throw new Refused('Diese Antworten gehören nicht zu diesem Abend.', 422);
        }
        $checked = [];
        foreach ($this->options as $question => $options) {
            $answer = $answers[$question] ?? null;
            if (!\in_array($answer, $options, true)) {
                throw new Refused('Bitte beantworte jede Frage.', 422);
            }
            $checked[$question] = $answer;
        }

        return $checked;
    }
}
