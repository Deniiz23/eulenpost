# Credits

Eulenpost is a project by [Deniiz23](https://github.com/Deniiz23), who had the idea, made the decisions and tested it. [Claude Code](https://claude.com/claude-code) wrote the code, including the scripts that make the models, pictures and sounds. What comes from other people:

| What | Source | License |
|---|---|---|
| Snowy owl, `public/models/owl.glb` | ["Day 20 - Snowy Owl"](https://sketchfab.com/3d-models/day-20-snowy-owl-745c105544784b9a80bbec49cccd1580) by [Lilly!](https://sketchfab.com/LillyanneTr) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Surface of the moon, `public/textures/moon.jpg` | [CGI Moon Kit](https://svs.gsfc.nasa.gov/4720), NASA's Scientific Visualization Studio | No copyright in the US, credit requested ([NASA guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/)) |
| Rock and shore in `public/models/castle.glb`, simplified | [Coastal Cliff 04](https://polyhaven.com/a/coastal_cliff_04), [Namaqualand Cliff 02](https://polyhaven.com/a/namaqualand_cliff_02), Poly Haven | CC0 |
| Trees in the same file, as pictures | [Fir Tree 01](https://polyhaven.com/a/fir_tree_01), [Pine Tree 01](https://polyhaven.com/a/pine_tree_01), Poly Haven | CC0 |
| Stone, slate and rock textures in the same file, rearranged | [Medieval Blocks 03](https://polyhaven.com/a/medieval_blocks_03), [Roof Slates 03](https://polyhaven.com/a/roof_slates_03), [Rock Face 03](https://polyhaven.com/a/rock_face_03), [Mossy Rock](https://polyhaven.com/a/mossy_rock), Poly Haven | CC0 |
| `src/audio/dragon.mp3`, cut, slowed down and mixed in `tools/dragon` | ["Monster snarls"](https://opengameart.org/content/monster-snarls) by Darsycho, OpenGameArt | CC0 |
| Typeface IM Fell English | [Fontsource](https://fontsource.org/fonts/im-fell-english), © 2007 Igino Marini | SIL OFL 1.1 |
| Typeface La Belle Aurore | [Fontsource](https://fontsource.org/fonts/la-belle-aurore), Kimberly Geswein | SIL OFL 1.1 |
| Three.js | [threejs.org](https://threejs.org) | MIT |
| AgX tone mapping, `film()` in `src/scene/hall/light.ts`, shortened | [Three.js](https://github.com/mrdoob/three.js/blob/r188/src/renderers/shaders/ShaderChunk/tonemapping_pars_fragment.glsl.js), after [Filament](https://github.com/google/filament/pull/7236) and [Benjamin Wrensch](https://github.com/MissingDeadlines/iolite/discussions/12) | MIT, Apache 2.0 |

`npm run build` puts the license texts of Three.js and both typefaces into `dist/licenses.txt`. The notices for the AgX code are in [`public/notices.txt`](public/notices.txt), which is copied into the build.

## Changes to the owl

Wings, tail, head, breast and legs have separate feathers. The eyes are redrawn and have lids. The plumage is also painted into the textures, and the textures were reduced to 1024 px and converted to WebP.

CC BY requires attribution. The app shows it on the overview, and it is in the source of `index.html`. Please keep both. The license also covers the pictures that show the owl: `public/icons`, `public/stills/owl-*`, `public/social.jpg`, `docs/logo.webp`, `docs/owl.webp`, `docs/owl.de.webp` and `docs/flight.webp`.

## Everything else

All other models, pictures and sounds were made for this project and are under the [MIT license](LICENSE). It does not cover names and motifs from Harry Potter, see the [README](README.md#unofficial-fan-project). Models, textures and sounds come from the scripts in `tools`, screenshots from the running app.
