<?php

declare(strict_types=1);

namespace Eulenpost;

/** One evening of the plan, see `Setup`. */
final readonly class Evening
{
    /**
     * @param array<string, list<string>> $options options by question id
     * @param int                         $worth   points for every hit
     */
    private function __construct(public array $options, public int $worth)
    {
    }

    /**
     * @param list<array<string, mixed>> $plan
     *
     * @return array<int, self> by number, the first evening is 1
     */
    public static function all(array $plan): array
    {
        $evenings = [];
        foreach ($plan as $i => $evening) {
            // The finale counts twice.
            $evenings[$i + 1] = new self(array_column($evening['questions'], 'options', 'id'), $i === array_key_last($plan) ? 20 : 10);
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
