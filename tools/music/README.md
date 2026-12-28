# Hintergrundmusik rendern

`render.py` enthält Noten und Instrumente eines eigenen Walzers in d-Moll (Celesta, Harfe, Streicher) und rechnet ihn als nahtlose Schleife von 48 Takten, gut 68 Sekunden. Die Filmmusik kommt hier nicht vor, auch nicht als Zitat.

## Eigene Aufnahme statt des Walzers

Liegt eine Aufnahme unter `public/audio/title.mp3`, spielt die App sie von vorn bis hinten und beginnt dann wieder. Fehlt sie, läuft der Walzer. Der Ordner steht in `.gitignore`: Gekaufte Musik darf nicht ins Repo.

## Walzer rendern

```sh
tools/make.sh music
```

Wer Tempo, Taktzahl oder `LEAD` ändert, passt auch `LOOP_SECONDS` und `MARGIN` in `src/audio/night-sounds.ts` an.
