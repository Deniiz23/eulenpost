# Eulenpost

Animierte Einladung und danach Tippspiel für zwei Personen, die eine Serie zusammen schauen.

## Befehle

- `npm run dev`: Entwicklungsserver, auch im WLAN erreichbar
- `npm run api`: Server des Tippspiels für den Entwicklungsserver. Braucht `composer --working-dir=api install`. Danach unter `/setup` das Spiel anlegen und einen der persönlichen Links öffnen
- `npm test`: Vitest
- `npm run build`: Typprüfung und Build nach `dist/`
- `npm run build:demo`: die öffentliche Demo nach `dist-demo/`, unter `/eulenpost/` und ohne `/setup`. GitHub Actions veröffentlicht sie bei jedem Merge nach `main` unter https://deniiz23.github.io/eulenpost/demo. In TypeScript Dateien aus `public/` deshalb nur über `import.meta.env.BASE_URL` laden, in HTML und CSS setzt Vite den Pfad selbst ein
- `npm run check`: Tests (Vitest und PHPUnit) und Build. Läuft auch in GitHub Actions, bei jedem Push auf `main` und jedem Pull Request
- `npm run e2e`: baut die App und spielt sie in WebKit durch, stumm und mit eigener leerer Datenbank: Einladung, ein Abend, die Demo, das ganze Finale und seine Ausfälle (`e2e/`). Dauert gut vier Minuten, deshalb nicht Teil von `check`. Vor jedem Pull Request, der Szene, Ablauf oder Tippspiel ändert. Beim ersten Mal vorher `npx playwright install webkit`
- `docker compose -f deploy/compose.yaml up -d`: liefert den Build samt Tippspiel aus. Vorher `npm run build` und `composer --working-dir=api install --no-dev`
- `npm run preview`: den Build ausliefern, für Tests auf dem Handy
- `tools/make.sh cup`: erzeugt Modelle, Bilder und Töne neu, mit festen Versionen von Blender und allen Paketen. Namen und Dauer: `tools/README.md`

## Aufbau

- `src/main.ts`: Ablauf und Bedienung, verbindet Szene und Ton
- `src/scene/`: Three.js. `stage.ts` hält Renderer und Zeitschleife, `flight.ts` (Flugbahn) und `opening.ts` (Ablauf der Brieföffnung) sind reine, getestete Funktionen
- `config/de.json`, `config/en.json`: alle sichtbaren Texte, je Sprache eine Datei mit denselben Schlüsseln und Platzhaltern. Das prüfen `tsc` und `text.test.ts`. `unnamed` steht im Brief, solange niemand Namen eingetragen hat. In `index.html`, `setup.html` und `demo.html` stehen nur Schlüssel (`data-text`, `data-label`, `data-alt`)
- `src/text.ts`: die Sprache der Seite. Sie steht je Seitenaufruf fest, ein Wechsel lädt neu. Zuerst gilt die Sprache des Spiels, die sich das Gerät merkt, sonst die des Browsers, sonst Englisch. Eine weitere Sprache: Datei kopieren, übersetzen, in `TEXTS` eintragen, dazu ihr Genitiv in `possessive`. Den Umschalter für `/setup` und `/demo` baut `src/languages.ts`
- `config/evenings.json`: Vorgaben für `/setup`: Zahl der Abende, Erscheinungstag jeder Folge in Deutschland (`releases`), Uhrzeit und welche Fragen zu welchem Abend gehören. Ihre Texte stehen unter derselben `id` in den Sprachdateien. `questions` hat Sätze für sieben Abende, damit es mit dem Finale für höchstens acht reicht. `{me}` und `{guest}` stehen für die Namen der beiden, `{ich}` und `{gast}` gelten in jeder Sprache auch. Fragen dürfen nichts über die Handlung verraten
- Für eine andere Geschichte: `config/` und `public/` austauschen, dazu die Farben der Häuser (`houses.ts`, `award.ts`). Die 3D-Szenen selbst bleiben Eule, Schloss und Halle
- `src/plan.ts`: der Plan aus Brief und Abenden, reine, getestete Funktionen. `propose` baut ihn aus `config/`: jeder Abend an dem Tag, an dem seine letzte Folge erscheint, nach dem Ende der Staffel wöchentlich ab einem der nächsten Montage, mit drei Tagen Vorlauf. Für ein neues Spiel gilt das schon ab dem Start der Staffel (`proposeNew`). Ab dem Einrichten gilt nur noch, was der Server gespeichert hat. Zeiten sind Ortszeit ohne Zeitzone. `src/evenings.ts` hält die Abende des laufenden Spiels, `arrange` tauscht sie aus: `EVENINGS` also nie beim Laden eines Moduls auswerten
- `api/`: Server des Tippspiels, PHP mit SQLite und ohne Framework. `Game.php` enthält die Regeln des Tippspiels: Sichtbarkeit, Punkte und dass Tipps ohne Zeitgrenze offen bleiben, bis beide versiegelt haben. Die Regeln des Buchs stehen in `Book.php`, `public/index.php` macht nur HTTP. Eine Ablehnung (`Refused`) nennt nur einen Grund wie `tips-sealed`, den Satz dazu hat `errors` in den Sprachdateien. Spieler sind ihre Position, 0 ist, wer das Spiel angelegt hat. Der Server merkt sich auch die Zusage: Wer mit dem Link der Eingeladenen testet und zusagt, muss danach die Zeile in `acceptances` löschen, sonst erscheint die Einladung dort nicht mehr. Das Testgerät merkt sich die Zusage auch selbst und zeigt die Einladung erst wieder, wenn seine Website-Daten gelöscht sind. Erneut meldet es sie nur, wenn der Server sie nie bekommen hat
- `setup.html`, `src/setup.ts`, `src/plan-editor.ts`: die Seite `/setup` für Sprache, Namen, Häuser, Brief, Termine und Fragen. Der Sprachwechsel übersetzt nur unveränderte Vorgaben (`translatePlan`), eigene Texte bleiben. Die Regeln stehen in `api/src/Setup.php`: Anlegen kann jeder, solange es kein Spiel gibt, ändern nur Spieler 0. Die persönlichen Links entstehen dabei und bleiben gleich. Nach dem ersten Tipp für einen Abend stehen dessen Fragen fest, nach dem ersten Tipp, Text oder Foto zu einem Abend auch die Zahl der Abende. Termine sperren nichts und lassen sich immer verschieben
- `demo.html`, `src/demo.ts`: die Seite `/demo`. Sie zeigt die App in einem Rahmen (`/?demo=finale`) und darunter die Szenen. `src/demo-game.ts` spielt dort den Server, mit dem Spiel aus `config/demo.json` und den Regeln aus `Game.php` und `Book.php`: Ändert sich dort eine Regel, dann auch hier. Termine zählen ab heute. `src/storage.ts` trennt den Speicher: Die Demo benutzt `sessionStorage`, die App `localStorage`. Nur die umgeschaltete Sprache merkt sich auch `/demo` dort. Beide greifen nur darüber zu
- `src/houses.ts`: die vier Häuser, benannt nach ihren Steinen. Farben der Seite hier, Farben der Szene in `src/scene/award.ts`, Bilder aus `tools/hourglass/`. Die Tiere auf den Toren der Halle sind fest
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
- `src/handwriting.ts`: schreibt den Text der Einladung Wort für Wort. `main.ts` setzt ihn bei jedem Öffnen neu, vergangene Abende streicht danach das Stylesheet durch (`.stroke`)
- `src/scene/cup.ts`: der Hauspokal für die Verleihung. Licht, Kristall und Flamme entstehen im Shader, das Modell kommt aus `tools/cup/`
- `tools/landscape/`, `tools/hall/`, `tools/letter/`, `tools/candle/`, `tools/hourglass/`: Blender-Skripte für alle gerenderten Bilder. `tools/cup/`: der Pokal als 3D-Modell. `tools/castle/`: das Schloss des Fluges als 3D-Modell, aus dem Aufbau von `tools/landscape/` und Aufnahmen von Poly Haven, die nicht im Repo liegen
- `src/audio/`: im Browser erzeugte Töne und der Walzer im Hintergrund, eine nahtlose Schleife aus `tools/music/`. Das Brüllen des Drachen ist aus freien Aufnahmen gemischt (`tools/dragon/`). Liegt eine eigene Aufnahme unter `public/audio/title.mp3`, spielt die App sie statt des Walzers

## Regeln

- Mobil im Hochformat zuerst. `prefers-reduced-motion` beachten.
- Keine Original-Logos, Wappen oder Bilder aus Filmen und Serie. Gekaufte Musik nie in Git, siehe `tools/music/README.md`.
- Jede fremde Datei kommt mit Quelle und Lizenz in `CREDITS.md`.
- Änderungen in kurzen Branches (`feat/…`, `fix/…`) mit Pull Request, vorher `npm run check`, Merge per Merge-Commit. Conventional Commits auf Englisch.
- Code und Kommentare auf Englisch. Sichtbare Texte nur in `config/de.json` und `config/en.json`, immer in beiden.
