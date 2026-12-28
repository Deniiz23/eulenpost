<?php

declare(strict_types=1);

namespace Eulenpost;

/** The request breaks a rule of the game. The message is shown to the player. */
final class Refused extends \DomainException
{
    public function __construct(string $message, public readonly int $status = 409)
    {
        parent::__construct($message);
    }
}
