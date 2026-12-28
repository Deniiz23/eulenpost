<?php

declare(strict_types=1);

namespace Eulenpost;

/** The request breaks a rule of the game. The page turns the reason into a sentence, see `errors` in `config/en.json`. */
final class Refused extends \DomainException
{
    /** @param array<string, int> $values for the placeholders of the sentence */
    public function __construct(string $reason, public readonly int $status = 409, public readonly array $values = [])
    {
        parent::__construct($reason);
    }
}
