<div align="center">

<img src="docs/logo.webp" width="128" alt="Eine Schneeeule hält einen Brief mit rotem Wachssiegel">

# Eulenpost

Eine Eule bringt eine 3D-Einladung aufs Handy. Danach wird daraus ein Tippspiel für zwei.

<p>
  <a href="https://github.com/Deniiz23/eulenpost/actions/workflows/check.yml"><img src="https://img.shields.io/github/actions/workflow/status/Deniiz23/eulenpost/check.yml?label=check&labelColor=0b1a33" alt="Check"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-f3cf8a?labelColor=0b1a33" alt="MIT-Lizenz"></a>
  <a href="https://www.typescriptlang.org"><img src="https://img.shields.io/badge/TypeScript-0b1a33?logo=typescript&logoColor=f3cf8a" alt="TypeScript"></a>
  <a href="https://threejs.org"><img src="https://img.shields.io/badge/Three.js-0b1a33?logo=threedotjs&logoColor=f3cf8a" alt="Three.js"></a>
  <a href="https://www.php.net"><img src="https://img.shields.io/badge/PHP%208.4%2B-0b1a33?logo=php&logoColor=f3cf8a" alt="PHP 8.4+"></a>
  <a href="https://sqlite.org"><img src="https://img.shields.io/badge/SQLite-0b1a33?logo=sqlite&logoColor=f3cf8a" alt="SQLite"></a>
  <a href="https://www.blender.org"><img src="https://img.shields.io/badge/Blender-0b1a33?logo=blender&logoColor=f3cf8a" alt="Blender"></a>
  <a href="https://claude.com/claude-code"><img src="https://img.shields.io/badge/Claude%20Code-0b1a33?logo=claude&logoColor=f3cf8a" alt="Claude Code"></a>
</p>

[Starten](#starten) · [Anpassen](#anpassen) · [Selbst hosten](#selbst-hosten) · [English](README.md)

<img src="docs/flight.webp" width="300" alt="Flug über einen nächtlichen See, zwischen den Türmen eines Schlosses hindurch bis vor das Tor">

</div>

Eine Eule fliegt aus der Nacht heran, landet vor dir und hält dir einen Brief hin, in dem dein Name steht. Brichst du das Siegel, bist du eingeladen, Abend für Abend zusammen eine Serie zu schauen.

Ich habe diese Web-App als Geschenk gebaut. Die Einladung läuft im Browser des Handys. Nach der Zusage wird daraus ein kleines Spiel für zwei: Vor jedem Abend tippt ihr beide, was passieren wird, und seht die Antworten des anderen erst, wenn ihr beide versiegelt habt. Dazu gibt es ein Buch, in das von jedem Abend ein Foto und ein Satz kommen.

| Die Eule kommt an | Der Brief schreibt sich selbst | Eine Kerze je Abend |
|---|---|---|
| ![Eine Schneeeule mit einem Brief im Schnabel vor einem Schloss bei Nacht](docs/owl.webp) | ![Ein handgeschriebener Brief auf Pergament](docs/letter.de.webp) | ![Übersicht mit sieben Kerzen, zwei Stundengläsern und dem Termin der nächsten Folge](docs/overview.de.webp) |

Die App spricht Deutsch und Englisch. Die Sprache wählst du beim Einrichten.

## Von KI geschrieben

Ich bin Fullstack-Entwickler mit Schwerpunkt PHP. Den gesamten Code hier hat [Claude Code](https://claude.com/claude-code) geschrieben, auch die Blender-Skripte für das Schloss. Von mir sind die Idee und die Entscheidungen. Ich habe auf dem iPhone getestet und zurückgegeben, was noch nicht gut genug war. Allein die Eule brauchte mehrere Runden.

Ich habe nicht jede Zeile gelesen. Für Frontend und Server gibt es Unit-Tests, dazu Browsertests, die sich in WebKit durch die App klicken. Wenn dir etwas komisch vorkommt, mach gern ein Issue auf.

## Ein Blick in den Code

- Das Licht des Schlosses rechnet Blender, nicht das Handy. Es steckt in einem Bild mit je einem Kanal für Feuer, Mond und Himmel, und [`castle.ts`](src/scene/castle.ts) mischt sie während des Flugs.
- Der See und die Spiegelungen der Boote benutzen dieselben Wellen ([`water.ts`](src/scene/water.ts)). Mit getrennten Wellen sahen die Boote aufgeklebt aus.
- Der Walzer im Hintergrund ist ein Python-Skript. In [`render.py`](tools/music/render.py) stehen die Noten, daraus rechnet es eine nahtlose Schleife. Die meisten anderen Töne entstehen mit Web Audio im Browser ([`night-sounds.ts`](src/audio/night-sounds.ts)).
- Die Spielregeln stehen in einer PHP-Klasse, [`Game.php`](api/src/Game.php), dahinter liegt SQLite.
- Ohne WebGL, oder wenn am Gerät reduzierte Bewegung eingestellt ist, zeigt die App Standbilder statt 3D.

Das Frontend ist TypeScript mit Three.js und Vite, ohne UI-Framework.

## Starten

Eine öffentliche Demo gibt es nicht, aber du kannst sie selbst starten. Du brauchst Node 22.12 oder neuer:

```sh
npm install
npm run dev
```

Öffne `/demo` unter der Adresse, die der Befehl ausgibt. Eine Leiste am unteren Rand führt dich durch ein erfundenes Spiel, von der Einladung bis zum Finale. Zeig sie deinem Gast nicht, sie verrät das Finale.

Ein eigenes Spiel braucht zusätzlich PHP ab 8.4 mit SQLite und mbstring sowie Composer. In einem zweiten Terminal:

```sh
composer --working-dir=api install
npm run api
```

Öffne dann `/setup`. Trag zwei Namen ein und wähle für beide ein Haus. Danach bekommt jeder von euch einen persönlichen Link. Oben schaltest du zwischen Deutsch und Englisch um, für die Seite und für die Einladung. Alles andere ist schon ausgefüllt: der Brief, sieben Abende an den Tagen, an denen die Folgen in Deutschland erscheinen, und je vier Fragen. Hat die Staffel schon begonnen, starten eure Abende an einem der nächsten Montage, einer pro Woche.

Wer diese Seite zuerst öffnet, legt das Spiel an, und wer einen persönlichen Link kennt, kann als diese Person spielen. Lass die App also im Heimnetz oder setze einen Login davor.

| Befehl | Was er macht |
|---|---|
| `npm run check` | Unit-Tests und Build |
| `npm run e2e` | Browsertests, etwa vier Minuten. Vorher einmal `npx playwright install webkit` |

## Anpassen

Dafür musst du keinen Code anfassen. Wer das Spiel angelegt hat, ändert auf der Seite `/setup`

- Namen und Häuser. Stundengläser, Kerzen, Banner und Feuerwerk richten sich danach
- die Sprache
- den Brief, mit Vorschau daneben
- die Zahl der Abende (zwei bis acht), ihre Termine und Folgen
- die Fragen des Tippspiels und ihre Antworten

<p align="center"><img src="docs/setup.de.webp" width="600" alt="Die Einrichtungsseite: zwei Namen, je vier Stundengläser zur Auswahl und der Brief mit einer Vorschau auf Pergament"></p>

Termine kannst du jederzeit verschieben, und vergangene Abende sind im Brief durchgestrichen. Sobald einer von euch für einen Abend Tipps versiegelt hat, stehen dessen Fragen und die Zahl der Abende fest.

Wer mehr will, forkt das Repo. Die Vorgaben und alle Texte stehen in Dateien. Nach einer Änderung einmal `npm run build` ausführen.

| Datei | Inhalt |
|---|---|
| `config/de.json`, `config/en.json` | alle Texte der App, auch der vorgegebene Brief und die Fragen |
| `config/evenings.json` | die Erscheinungstage und welche Fragen zu welchem Abend gehören |
| `config/demo.json` | das erfundene Spiel der Demo |
| `public/audio/title.mp3` | eigene Musik statt des Walzers (von Git ignoriert) |

Für eine weitere Sprache kopierst du `config/en.json`, übersetzt sie und trägst die neue Datei in [`src/text.ts`](src/text.ts) ein. Dort braucht auch `possessive` die Regel für „Claras“ in dieser Sprache. Fehlt ein Text, melden das Build und Tests.

Wie du Modelle, Bilder oder Töne neu erzeugst, steht in [`tools/README.md`](tools/README.md). Den Aufbau des Codes beschreibt [`CLAUDE.md`](CLAUDE.md).

## Selbst hosten

Du brauchst Docker und alles aus [Starten](#starten).

```sh
npm run build
composer --working-dir=api install --no-dev
docker compose -f deploy/compose.yaml up -d
```

Die App läuft dann unter `http://localhost:8082`, eingerichtet wird sie unter `/setup`. Eure Handys erreichen sie nur, wenn du die Adresse des Rechners vor den letzten Befehl setzt, zum Beispiel `LISTEN=192.168.1.10:8082`. Mach das vor dem Einrichten, dann stimmen auch die persönlichen Links.

Alles Eingerichtete, die Links, Tipps und Fotos liegen im Docker-Volume `eulenpost_data`. Für einen Neuanfang beendest du die App mit `docker compose -f deploy/compose.yaml down -v`. Das löscht sie alle. `--no-dev` entfernt PHPUnit. Führe vor dem nächsten Testlauf `composer --working-dir=api install` aus.

## Inoffizielles Fanprojekt

Eulenpost steht in keiner Verbindung zu Warner Bros., HBO oder J. K. Rowling und ist von ihnen weder genehmigt noch unterstützt. Ich verdiene damit kein Geld. Logos, Bilder oder Musik aus den Filmen, der Serie oder den Spielen sind nicht enthalten. Namen und Motive aus Harry Potter kommen in Texten und Bildern vor. Die Rechte daran liegen bei Warner Bros. Entertainment Inc., die Verlagsrechte bei J. K. Rowling. Die MIT-Lizenz gilt dafür nicht.

## Lizenz

[MIT](LICENSE) für alles, was für dieses Projekt entstanden ist, soweit von KI geschriebener Code überhaupt urheberrechtlich geschützt ist. Die Eule, als Modell und auf den Bildern, beruht auf [„Day 20 - Snowy Owl“](https://sketchfab.com/3d-models/day-20-snowy-owl-745c105544784b9a80bbec49cccd1580) von [Lilly!](https://sketchfab.com/LillyanneTr) und bleibt unter [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Alle Quellen stehen in [CREDITS.md](CREDITS.md).
