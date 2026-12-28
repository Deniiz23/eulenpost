# Bilder, Modelle und Töne neu erzeugen

```sh
tools/make.sh cup            # eines davon
tools/make.sh hall castle    # mehrere
tools/make.sh all            # alles, gut eine halbe Stunde
```

| Name | Erzeugt | Dauer auf einem M5 |
|---|---|---|
| `landscape` | Schloss und See im Tal, das Boot | 1 min |
| `letter` | Umschlag, Siegel, Pergament | 2 min |
| `candle` | die beiden Kerzen | 30 s |
| `hourglass` | Stundengläser und ihre Steine | 35 s |
| `cup` | der Hauspokal | 3 min |
| `hall` | die Große Halle | 15 bis 22 min |
| `castle` | das Schloss des Fluges | 7 min |
| `music` | der Walzer | 6 s |
| `dragon` | das Brüllen des Drachen | 3 s |

- Voraussetzung: `npm install` und `brew install uv webp ffmpeg lame`. Blender (als Python-Modul) und alle Pakete lädt `uv` in genau den Versionen aus `uv.lock`. Aufnahmen von Poly Haven und OpenGameArt lädt der Befehl beim ersten Mal selbst, für das Schloss 1,5 GB, und prüft, ob sie heil angekommen sind.
- Die Ergebnisse überschreiben die Dateien in `public/` und `src/audio/`. `git diff --stat` zeigt, was sich geändert hat, `git checkout -- public src/audio` holt den alten Stand zurück. Neue Bilder sehen gleich aus, unterscheiden sich aber auch ohne Änderung an den Skripten in einzelnen Bytes.
- Zwischenergebnisse liegen in `tools/.cache/`, nicht in Git. Der Ordner darf jederzeit weg.
- Ein einzelnes Skript läuft mit `uv run --project tools python tools/hall/render.py …`. Was es erwartet, steht in seinen ersten Zeilen.
- Nicht aus Skripten kommen die Standbilder in `public/stills/`, das Bild des Pokals (`cup/README.md`) und die Symbole in `public/icons/`: Das sind Aufnahmen der laufenden App. Die Eule ist ein bearbeitetes fremdes Modell, siehe `CREDITS.md`.
