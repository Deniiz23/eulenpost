<?php

declare(strict_types=1);

namespace Eulenpost;

/** Reads and writes the SQLite database. The rules are in `Game` and `Book`. */
final class Store
{
    /** Evening number for texts that belong to no single evening, such as the wish. */
    public const int NO_EVENING = 0;

    private \PDO $db;

    public function __construct(string $file)
    {
        $this->db = new \PDO("sqlite:$file", options: [\PDO::ATTR_DEFAULT_FETCH_MODE => \PDO::FETCH_ASSOC]);
        $this->db->exec('PRAGMA busy_timeout = 3000');
        $this->db->exec('CREATE TABLE IF NOT EXISTS players (player INTEGER PRIMARY KEY, name TEXT NOT NULL, house TEXT NOT NULL, key TEXT NOT NULL)');
        $this->db->exec('CREATE TABLE IF NOT EXISTS plan (id INTEGER PRIMARY KEY CHECK (id = 1), content TEXT NOT NULL)');
        $this->db->exec('CREATE TABLE IF NOT EXISTS tips (evening INTEGER, player INTEGER, answers TEXT NOT NULL, saved_at TEXT NOT NULL, PRIMARY KEY (evening, player))');
        $this->db->exec('CREATE TABLE IF NOT EXISTS solutions (evening INTEGER PRIMARY KEY, answers TEXT NOT NULL, saved_at TEXT NOT NULL)');
        $this->db->exec('CREATE TABLE IF NOT EXISTS acceptances (player INTEGER PRIMARY KEY, saved_at TEXT NOT NULL)');
        $this->db->exec('CREATE TABLE IF NOT EXISTS texts (evening INTEGER, player INTEGER, kind TEXT, content TEXT NOT NULL, saved_at TEXT NOT NULL, PRIMARY KEY (evening, player, kind))');
        // Stored in the database so that a backup of the file includes the photos.
        $this->db->exec('CREATE TABLE IF NOT EXISTS photos (evening INTEGER, player INTEGER, version TEXT NOT NULL, image BLOB NOT NULL, saved_at TEXT NOT NULL, PRIMARY KEY (evening, player))');
    }

    /**
     * Runs the callback in a transaction that keeps other writers out between its check and its save.
     *
     * @param \Closure(): void $work
     */
    public function exclusively(\Closure $work): void
    {
        $this->db->exec('BEGIN IMMEDIATE');
        try {
            $work();
            $this->db->exec('COMMIT');
        } catch (\Throwable $error) {
            $this->db->exec('ROLLBACK');
            throw $error;
        }
    }

    /** @return list<array{name: string, house: string, key: string}> */
    public function players(): array
    {
        return $this->db->query('SELECT name, house, key FROM players ORDER BY player')->fetchAll();
    }

    /** @param list<array{name: string, house: string, key: string}> $players */
    public function savePlayers(array $players): void
    {
        $save = $this->db->prepare('REPLACE INTO players (player, name, house, key) VALUES (?, ?, ?, ?)');
        foreach ($players as $player => ['name' => $name, 'house' => $house, 'key' => $key]) {
            $save->execute([$player, $name, $house, $key]);
        }
    }

    /** @return array<string, mixed>|null the letter and the evenings, as `Setup` has saved them */
    public function plan(): ?array
    {
        $plan = $this->db->query('SELECT content FROM plan')->fetchColumn();

        return $plan ? json_decode($plan, true, flags: \JSON_THROW_ON_ERROR) : null;
    }

    /** @param array<string, mixed> $plan */
    public function savePlan(array $plan): void
    {
        $this->db->prepare('REPLACE INTO plan VALUES (1, ?)')->execute([json_encode($plan, \JSON_THROW_ON_ERROR | \JSON_UNESCAPED_UNICODE)]);
    }

    /** @return array<int, array<int, array<string, string>>> answers by evening and player */
    public function tips(): array
    {
        $tips = [];
        foreach ($this->db->query('SELECT evening, player, answers FROM tips') as $row) {
            $tips[$row['evening']][$row['player']] = json_decode($row['answers'], true, flags: \JSON_THROW_ON_ERROR);
        }

        return $tips;
    }

    /** @return array<int, array<string, string>> answers by evening */
    public function solutions(): array
    {
        return array_map(
            static fn (string $answers) => json_decode($answers, true, flags: \JSON_THROW_ON_ERROR),
            $this->db->query('SELECT evening, answers FROM solutions')->fetchAll(\PDO::FETCH_KEY_PAIR),
        );
    }

    /** @param array<string, string> $answers */
    public function saveTips(int $evening, int $player, array $answers, \DateTimeImmutable $now): void
    {
        $this->db->prepare('REPLACE INTO tips VALUES (?, ?, ?, ?)')->execute([$evening, $player, json_encode($answers, \JSON_THROW_ON_ERROR | \JSON_UNESCAPED_UNICODE), $now->format(\DATE_ATOM)]);
    }

    /** @param array<string, string> $answers */
    public function saveSolution(int $evening, array $answers, \DateTimeImmutable $now): void
    {
        $this->db->prepare('REPLACE INTO solutions VALUES (?, ?, ?)')->execute([$evening, json_encode($answers, \JSON_THROW_ON_ERROR | \JSON_UNESCAPED_UNICODE), $now->format(\DATE_ATOM)]);
    }

    /** @return array<int, array<int, array<string, string>>> by evening, player and kind */
    public function texts(): array
    {
        $texts = [];
        foreach ($this->db->query('SELECT evening, player, kind, content FROM texts') as $row) {
            $texts[$row['evening']][$row['player']][$row['kind']] = $row['content'];
        }

        return $texts;
    }

    public function saveText(int $evening, int $player, string $kind, string $content, \DateTimeImmutable $now): void
    {
        if ('' === $content) {
            $this->db->prepare('DELETE FROM texts WHERE evening = ? AND player = ? AND kind = ?')->execute([$evening, $player, $kind]);
        } else {
            $this->db->prepare('REPLACE INTO texts VALUES (?, ?, ?, ?, ?)')->execute([$evening, $player, $kind, $content, $now->format(\DATE_ATOM)]);
        }
    }

    /** @return array<int, array<int, string>> versions by evening and player */
    public function photos(): array
    {
        $photos = [];
        foreach ($this->db->query('SELECT evening, player, version FROM photos') as $row) {
            $photos[$row['evening']][$row['player']] = $row['version'];
        }

        return $photos;
    }

    public function photo(int $evening, int $player): ?string
    {
        $query = $this->db->prepare('SELECT image FROM photos WHERE evening = ? AND player = ?');
        $query->execute([$evening, $player]);

        return $query->fetchColumn() ?: null;
    }

    public function savePhoto(int $evening, int $player, string $image, \DateTimeImmutable $now): void
    {
        if ('' === $image) {
            $this->db->prepare('DELETE FROM photos WHERE evening = ? AND player = ?')->execute([$evening, $player]);

            return;
        }
        $query = $this->db->prepare('REPLACE INTO photos VALUES (?, ?, ?, ?, ?)');
        foreach ([$evening, $player, hash('xxh64', $image), $image, $now->format(\DATE_ATOM)] as $i => $value) {
            $query->bindValue($i + 1, $value, 3 === $i ? \PDO::PARAM_LOB : (\is_int($value) ? \PDO::PARAM_INT : \PDO::PARAM_STR));
        }
        $query->execute();
    }

    public function hasAccepted(int $player): bool
    {
        $query = $this->db->prepare('SELECT 1 FROM acceptances WHERE player = ?');
        $query->execute([$player]);

        return false !== $query->fetchColumn();
    }

    public function saveAcceptance(int $player, \DateTimeImmutable $now): void
    {
        $this->db->prepare('INSERT OR IGNORE INTO acceptances VALUES (?, ?)')->execute([$player, $now->format(\DATE_ATOM)]);
    }
}
