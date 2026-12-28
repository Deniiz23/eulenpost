# Eulenpost

Animierte Einladung und danach Tippspiel für zwei Personen, die eine Serie zusammen schauen.

## Befehle

- `npm run dev`: Entwicklungsserver, auch im WLAN erreichbar
- `npm run api`: Server des Tippspiels für den Entwicklungsserver. Braucht `composer --working-dir=api install` und `config/players.json` (Vorlage: `players.example.json`). Danach den persönlichen Link `/ich/<key>` öffnen
- `npm test`: Vitest
- `npm run build`: Typprüfung und Build nach `dist/`
- `npm run check`: Tests (Vitest und PHPUnit) und Build. Läuft auch in GitHub Actions, bei jedem Push auf `main` und jedem Pull Request
- `npm run e2e`: baut die App und spielt sie in WebKit durch, stumm und mit eigener leerer Datenbank: Einladung, ein Abend, das ganze Finale und seine Ausfälle (`e2e/`). Dauert gut vier Minuten, deshalb nicht Teil von `check`. Vor jedem Pull Request, der Szene, Ablauf oder Tippspiel ändert. Beim ersten Mal vorher `npx playwright install webkit`
- `docker compose -f deploy/compose.yaml up -d`: liefert den Build samt Tippspiel aus. Vorher `npm run build`, `composer --working-dir=api install --no-dev` und `config/players.json` anlegen
- `npm run preview`: den Build ausliefern, für Tests auf dem Handy
- `tools/make.sh cup`: erzeugt Modelle, Bilder und Töne neu, mit festen Versionen von Blender und allen Paketen. Namen und Dauer: `tools/README.md`

## Aufbau

- `src/main.ts`: Ablauf und Bedienung, verbindet Szene und Ton
- `src/scene/`: Three.js. `stage.ts` hält Renderer und Zeitschleife, `flight.ts` (Flugbahn) und `opening.ts` (Ablauf der Brieföffnung) sind reine, getestete Funktionen
- `config/story.json`: alle Texte, die zu dieser Geschichte gehören: Einladung, Eule, Hauspokal, Buch. `src/story.ts` reicht sie an die App, `vite.config.ts` setzt sie in `index.html` ein (`{{cup.name}}`). Im Code stehen nur Texte des Spiels selbst („Tipps abgeben“). Für eine andere Geschichte: `config/` und `public/` austauschen, dazu die Farben der Häuser (`award.ts`, `styles/`). Die 3D-Szenen selbst bleiben Eule, Schloss und Halle
- `config/evenings.json`: Termine und Fragen der sieben Abende, gemeinsame Quelle für App und Server. Hier wird ein Abend verschoben oder eine Frage geändert. `{0}` und `{1}` stehen für die Namen aus `players.json`. Jeder Abend hat vier Fragen, das verspricht der Text auf der Übersicht. `worth` sind die Punkte je Treffer, ohne Angabe zehn. Das Finale zählt doppelt. Fragen dürfen nichts über die Handlung verraten. `id` und Antworten nicht mehr ändern, sobald jemand getippt hat. Die Termine sperren nichts und lassen sich jederzeit verschieben
- `api/`: Server des Tippspiels, PHP mit SQLite und ohne Framework. `Game.php` enthält die Regeln des Tippspiels: Sichtbarkeit, Punkte und dass Tipps ohne Zeitgrenze offen bleiben, bis beide versiegelt haben. Die Regeln des Buchs stehen in `Book.php`, `public/index.php` macht nur HTTP. Spieler sind ihre Position in `players.json`, die Reihenfolge darf sich also nicht ändern. Der Server merkt sich auch die Zusage: Wer mit dem Link der Eingeladenen testet und zusagt, muss danach die Zeile in `acceptances` löschen, sonst erscheint die Einladung dort nicht mehr. Das Testgerät merkt sich die Zusage auch selbst und zeigt die Einladung erst wieder, wenn seine Website-Daten gelöscht sind. Erneut meldet es sie nur, wenn der Server sie nie bekommen hat
- `src/game.ts`: Zustand vom Server, `game-table.ts` Punktestand auf der Übersicht, `tip-sheet.ts` Tippbogen. Ohne Server oder persönlichen Link läuft nur die Einladung
- `src/book.ts`: das Buch der Abende. Je Abend ein Foto, ein Satz und eine Geheimfrage, am Ende der Wunsch für den Pokal. Die Regeln stehen in `api/src/Book.php`: Sätze und Fotos des anderen bleiben bis nach dem Finale versiegelt, vom Wunsch erfährt man nur den des Siegers. Fotos verkleinert der Browser (`photo.ts`), sie liegen in `game.sqlite`. `drafts.ts` merkt sich angefangene Tipps und Texte auf dem Gerät
- App auf dem Home-Bildschirm: `public/manifest.json` hat absichtlich kein `start_url`. So startet die App unter dem persönlichen Link, von dem aus sie hinzugefügt wurde. iOS gibt ihr eigene Cookies. Symbole in `public/icons`, eine Aufnahme der Szene
- `src/overview.ts`: Übersicht mit einer Kerze je Abend, Startseite nach der Zusage
- `src/burning.ts`: Siegel drücken, Tinte aufleuchten lassen, Pergament ans Feuer übergeben. Für die Zusage und für versiegelte Tipps
- `src/scene/silver-owl.ts`: die Zusage. Das Pergament verglüht in kaltem Feuer, eine Eule aus Licht fliegt zum Schloss und zündet die Kerzen der Übersicht an. Zur Siegerehrung fliegt sie voraus in die Große Halle
- `src/ceremony.ts`: die Siegerehrung nach dem letzten Abend. Die Kamera folgt der Eule über den See, zwischen den Türmen hindurch in die Große Halle. Dort zählen die Stundengläser Abend für Abend neu, die Kerzen erlöschen, die Flamme im Pokal entscheidet, Banner und Feuerwerk feiern das Siegerhaus. Danach bleibt die Halle Hintergrund der Übersicht
  - Zeiten in `src/scene/finale.ts`, Flugbahn in `src/scene/passage.ts`, beides reine, getestete Funktionen
  - `src/scene/award.ts` führt Kamera, Schloss (`castle.ts`), Halle (`hall.ts`), Pokal (`cup.ts`) und Feuerwerk (`fireworks.ts`). Der Code wird samt `hall.glb` und `castle.glb` erst geladen, wenn die Ehrung ansteht
  - Schloss: das Modell zum Talbild, im Maßstab `WORLD` (`water.ts`), damit es vom Ufer aus deckungsgleich mit dem Bild steht. Am Anfang trägt es das Bild und legt es im Flug ab, deshalb sieht man keinen Wechsel. `castle.ts` zeichnet auch Berge, Wolken und See, `mirror.ts` die Spiegelbilder in See und nassem Pflaster
  - Halle: ein einfaches Modell mit je einer Aufnahme für Kerzen, Mond und Pokal, die `hall.ts` mischt. Stein, Tore, Flammen, Himmel und Banner liegen in `scene/hall/`
  - Das Licht von Schloss und Halle ist mit Cycles vorberechnet, nur für das, was der Flug zeigt. Wer Flugbahn oder Schlussansicht ändert, muss beide neu rechnen, sonst fehlen Mauern: `tools/castle`, `tools/hall`
  - Bis ein Gerät die Ehrung gezeigt hat (`ceremony-seen` im `localStorage`), verrät es den Ausgang des letzten Abends nicht: `isVeiled` in `game-table.ts`. Antippen überspringt sie, danach lässt sie sich wiederholen
  - Lädt die Halle nicht, fällt die Grafik im Flug aus oder reicht zweimal der Speicher nicht (`hall-attempts`), zeigt `main.ts` die Bilder aus `still.ts`
- `src/scene/water.ts`: das Wellenfeld. See (`landscape.ts`) und Boote (`boats.ts`) spiegeln über dieselben Wellen, sonst wirken die Boote aufgeklebt
- `src/scene/course.ts`: die geschwungene Fahrlinie der Boote, eine reine, getestete Funktion. `boats.ts` stellt die 3D-Boote darauf und zeichnet Spiegelung, Laternenlicht und Kielwasser
- `src/scene/still.ts`: Bilder statt 3D, ohne WebGL und bei `prefers-reduced-motion`
- `src/handwriting.ts`: schreibt den Text der Einladung Wort für Wort
- `src/scene/cup.ts`: der Hauspokal für die Verleihung. Licht, Kristall und Flamme entstehen im Shader, das Modell kommt aus `tools/cup/`
- `tools/landscape/`, `tools/hall/`, `tools/letter/`, `tools/candle/`, `tools/hourglass/`: Blender-Skripte für alle gerenderten Bilder. `tools/cup/`: der Pokal als 3D-Modell. `tools/castle/`: das Schloss des Fluges als 3D-Modell, aus dem Aufbau von `tools/landscape/` und Aufnahmen von Poly Haven, die nicht im Repo liegen
- `src/audio/`: im Browser erzeugte Töne und der Walzer im Hintergrund, eine nahtlose Schleife aus `tools/music/`. Das Brüllen des Drachen ist aus freien Aufnahmen gemischt (`tools/dragon/`). Liegt eine eigene Aufnahme unter `public/audio/title.mp3`, spielt die App sie statt des Walzers

## Regeln

- Mobil im Hochformat zuerst. `prefers-reduced-motion` beachten.
- Keine Original-Logos, Wappen oder Bilder aus Filmen und Serie. Gekaufte Musik nie in Git, siehe `tools/music/README.md`.
- Jede fremde Datei kommt mit Quelle und Lizenz in `CREDITS.md`.
- Änderungen in kurzen Branches (`feat/…`, `fix/…`) mit Pull Request, vorher `npm run check`, Merge per Merge-Commit. Conventional Commits auf Englisch.
- Code und Kommentare auf Englisch, sichtbare Texte auf Deutsch.
