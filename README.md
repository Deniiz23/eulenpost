<div align="center">

<img src="docs/logo.webp" width="128" alt="A snowy owl holding a letter with a red wax seal">

# Eulenpost

An owl brings a 3D invitation to your phone. Then it becomes a guessing game for two.

<p>
  <a href="https://github.com/Deniiz23/eulenpost/actions/workflows/check.yml"><img src="https://img.shields.io/github/actions/workflow/status/Deniiz23/eulenpost/check.yml?label=check&labelColor=0b1a33" alt="Check"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-f3cf8a?labelColor=0b1a33" alt="MIT license"></a>
  <a href="https://www.typescriptlang.org"><img src="https://img.shields.io/badge/TypeScript-0b1a33?logo=typescript&logoColor=f3cf8a" alt="TypeScript"></a>
  <a href="https://threejs.org"><img src="https://img.shields.io/badge/Three.js-0b1a33?logo=threedotjs&logoColor=f3cf8a" alt="Three.js"></a>
  <a href="https://www.php.net"><img src="https://img.shields.io/badge/PHP%208.4%2B-0b1a33?logo=php&logoColor=f3cf8a" alt="PHP 8.4+"></a>
  <a href="https://sqlite.org"><img src="https://img.shields.io/badge/SQLite-0b1a33?logo=sqlite&logoColor=f3cf8a" alt="SQLite"></a>
  <a href="https://www.blender.org"><img src="https://img.shields.io/badge/Blender-0b1a33?logo=blender&logoColor=f3cf8a" alt="Blender"></a>
  <a href="https://claude.com/claude-code"><img src="https://img.shields.io/badge/Claude%20Code-0b1a33?logo=claude&logoColor=f3cf8a" alt="Claude Code"></a>
</p>

[Run it](#run-it) · [Make it your own](#make-it-your-own) · [Host it](#host-it) · [Deutsch](README.de.md)

<img src="docs/flight.webp" width="300" alt="Flying over a lake at night, between the towers of a castle and down to its gate">

</div>

An owl flies out of the night, lands in front of you and holds out a letter with your name on it. Break the seal and you are invited to watch a TV series together, evening by evening.

I made this web app as a present. "Eulenpost" is German for owl post, and the invitation runs in the browser of a phone. Once you accept, it turns into a small game for two: before each evening you both guess what is going to happen, and neither of you sees the other's answers until both are sealed. There is also a book where you keep a photo and a sentence from every evening.

| The owl arrives | The letter writes itself | One candle per evening |
|---|---|---|
| ![A snowy owl with a letter in its beak in front of a castle at night](docs/owl.webp) | ![A handwritten letter on parchment](docs/letter.webp) | ![Overview with seven candles, two hourglasses and the date of the next episode](docs/overview.webp) |

The app speaks English and German. You choose the language when you set up the game.

## Written by AI

I am a full-stack PHP developer. All the code in this repo was written by [Claude Code](https://claude.com/claude-code), including the Blender scripts behind the castle. I had the idea, made the decisions, tested on an iPhone and sent things back when they weren't good enough. The owl alone took several rounds.

I have not read every line. There are unit tests for frontend and server, and browser tests that click through the app in WebKit. If you find something odd, please open an issue.

## Some things worth a look

- The castle is lit in Blender, not on the phone. Its light is stored as one picture with a channel each for fire, moon and sky, and [`castle.ts`](src/scene/castle.ts) mixes them while you fly.
- The lake and the reflections of the boats use the same waves ([`water.ts`](src/scene/water.ts)). With separate ones the boats looked pasted on.
- The background waltz is a Python script. [`render.py`](tools/music/render.py) holds the notes and computes a seamless loop. Most of the other sounds are made in the browser with Web Audio ([`night-sounds.ts`](src/audio/night-sounds.ts)).
- The rules of the game are in one PHP class, [`Game.php`](api/src/Game.php), with SQLite behind it.
- Without WebGL, or if someone prefers reduced motion, the app shows still pictures instead of 3D.

The frontend is TypeScript with Three.js and Vite, without a UI framework.

## Run it

There is no public demo, but you can play one yourself. You need Node 22.12 or newer:

```sh
npm install
npm run dev
```

Open `/demo` at the address it prints. A bar at the bottom takes you through a made-up game, from the invitation to the finale. Don't show it to your guest, it gives the finale away.

A game of your own also needs PHP 8.4 or newer with SQLite and mbstring, and Composer. Run this in a second terminal:

```sh
composer --working-dir=api install
npm run api
```

Then open `/setup`. Enter two names, pick a house for each, and you get a personal link for both of you. At the top you can switch between English and German, for the page and for the invitation. Everything else is filled in already: the letter, seven evenings on the days the episodes come out in Germany, and four questions for each. Once the season has begun, they start on one of the next Mondays instead, one a week.

Whoever opens that page first sets up the game, and anyone who knows a personal link can play as that person. So keep the app in your home network or put a login in front of it.

| Command | What it does |
|---|---|
| `npm run check` | unit tests and build |
| `npm run e2e` | browser tests, about four minutes. Run `npx playwright install webkit` once first |

## Make it your own

You don't need to touch any code for this. On the page `/setup`, whoever set up the game can change

- names and houses. The hourglasses, candles, banners and fireworks follow
- the language
- the letter, with a preview next to it
- the number of evenings (two to eight), their dates and episodes
- the questions of the guessing game and their answers

<p align="center"><img src="docs/setup.webp" width="600" alt="The setup page: two names, four hourglasses to choose from for each, and the letter with a preview on parchment"></p>

You can move a date at any time, and evenings that have passed are crossed out in the letter. Once one of you has sealed a guess for an evening, its questions stay as they are, and so does the number of evenings.

For anything beyond that, fork it. The defaults and all texts are in files. Run `npm run build` again after a change.

| File | Contents |
|---|---|
| `config/en.json`, `config/de.json` | every text of the app, with the default letter and questions |
| `config/evenings.json` | the release dates and which questions belong to which evening |
| `config/demo.json` | the made-up game of the demo |
| `public/audio/title.mp3` | your own music instead of the waltz (ignored by Git) |

To add a language, copy `config/en.json`, translate it and list the new file in [`src/text.ts`](src/text.ts), where `possessive` also needs to know how the language says "Clara's". The build and the tests tell you if a text is missing.

To rebuild models, pictures or sounds, see [`tools/README.md`](tools/README.md) (in German). [`CLAUDE.md`](CLAUDE.md) describes how the code is organised, also in German.

## Host it

You need Docker and everything from [Run it](#run-it).

```sh
npm run build
composer --working-dir=api install --no-dev
docker compose -f deploy/compose.yaml up -d
```

This serves the app at `http://localhost:8082`, and `/setup` sets it up. Your phones only reach it if you put the address of the computer in front of the last command, for example `LISTEN=192.168.1.10:8082`. Do that before you set up the game, so the personal links are right.

Everything you set up, the links, tips and photos are in the Docker volume `eulenpost_data`. To start over, stop the app with `docker compose -f deploy/compose.yaml down -v`, which deletes all of them. `--no-dev` removes PHPUnit, so run `composer --working-dir=api install` before you test again.

## Unofficial fan project

Eulenpost is not affiliated with or endorsed by Warner Bros., HBO or J. K. Rowling, and I don't make money with it. It contains no logos, pictures or music from the films, the series or the games. Names and motifs from Harry Potter do appear in the texts and pictures. They are trademarks of and © Warner Bros. Entertainment Inc., publishing rights © J. K. Rowling. The MIT license does not cover them.

## License

[MIT](LICENSE) for everything made for this project, as far as code written by an AI is protected by copyright at all. The owl, both the model and the pictures of it, is based on ["Day 20 - Snowy Owl"](https://sketchfab.com/3d-models/day-20-snowy-owl-745c105544784b9a80bbec49cccd1580) by [Lilly!](https://sketchfab.com/LillyanneTr) and stays under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [CREDITS.md](CREDITS.md) lists all sources.
