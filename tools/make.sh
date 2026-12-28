#!/bin/bash
# Regenerates pictures, models and sounds of the app. Example: tools/make.sh cup (see README.md)
set -euo pipefail
cd "$(dirname "$0")"

textures=../public/textures
models=../public/models
everything=(landscape letter candle hourglass cup hall castle music dragon)

# Blender and the rest in the versions of uv.lock.
python() { uv run --locked --quiet python "$@"; }

make_landscape() {
	python landscape/render.py "$cache/valley.png" valley 1 220
	cwebp -quiet -q 86 -alpha_q 90 -m 6 "$cache/valley.png" -o $textures/valley.webp
	python landscape/render.py "$cache/lake.png" lake 0.4 4
	ffmpeg -v error -y -i "$cache/lake.png" -vf format=gray "$cache/lake-gray.png"
	cwebp -quiet -q 60 -m 6 "$cache/lake-gray.png" -o $textures/lake.webp
	python landscape/boat.py $models/boat.glb 200
}

make_letter() {
	local layer name
	# Pillow does not read WOFF2.
	python -c "
import sys
from fontTools.ttLib import TTFont
font = TTFont('../node_modules/@fontsource/im-fell-english/files/im-fell-english-latin-400-normal.woff2')
font.flavor = None
font.save(sys.argv[1])" "$cache/fell.ttf"
	for layer in back pocket shaded flap lining seal parchment; do
		python letter/render.py "$cache/$layer.png" $layer picture 128 "$cache/fell.ttf"
	done
	python letter/shadow.py "$cache/pocket.png" "$cache/shaded.png" "$cache/shadow.png"
	for layer in back pocket flap lining shadow seal parchment; do
		case $layer in seal | parchment) name=$layer ;; *) name=envelope-$layer ;; esac
		cwebp -quiet -q 86 -alpha_q 92 "$cache/$layer.png" -o $textures/$name.webp
	done
	for layer in pocket flap seal; do
		python letter/render.py "$cache/$layer-normal.png" $layer normal 32 "$cache/fell.ttf"
		case $layer in seal) name=$layer ;; *) name=envelope-$layer ;; esac
		# Fills transparent areas with the neutral normal colour, which means a flat surface.
		cwebp -quiet -q 86 -blend_alpha 0x8080ff "$cache/$layer-normal.png" -o $textures/$name-normal.webp
	done
}

make_candle() {
	python candle/render.py "$cache/tall.png" tall 160
	python candle/render.py "$cache/stub.png" stub 160
	cwebp -quiet -q 88 -resize 200 480 "$cache/tall.png" -o $textures/candle.webp
	cwebp -quiet -q 88 -resize 200 480 "$cache/stub.png" -o $textures/candle-stub.webp
}

make_hourglass() {
	local kind
	for kind in frame {rubies,ambers,sapphires,emeralds}{,-top}; do
		python hourglass/render.py "$cache/$kind.png" $kind 200
		cwebp -quiet -q 86 -alpha_q 92 "$cache/$kind.png" -o $textures/hourglass-$kind.webp
	done
}

make_cup() {
	python cup/build.py $models/cup.glb
}

make_hall() {
	python hall/render.py "$cache" 256
	python hall/build.py "$cache" $models/hall.glb
}

make_castle() {
	python castle/scans.py "$cache/scans"
	node castle/path.mjs "$cache/path.json"
	# Intermediate results of the last run may be out of date.
	rm -f "$cache"/{picture.npz,land.npz,seen.npy}
	python castle/tiles.py "$cache/scans" "$cache/tiles"
	python castle/sprites.py "$cache/scans" "$cache/tiles"
	python castle/air.py "$cache/tiles"
	python castle/light.py "$cache/path.json" "$cache" "$cache/scans" 160
	python castle/build.py "$cache" "$cache/scans" "$cache/tiles" $models/castle.glb
}

make_music() {
	python music/render.py "$cache/waltz.wav"
	lame --quiet -h --abr 88 --lowpass 14 "$cache/waltz.wav" ../src/audio/waltz.mp3
}

make_dragon() {
	local name
	for name in monster-snarl-attack monster-snarls_0; do
		test -f "$cache/$name.ogg" && continue
		curl -fsS -o "$cache/$name.part" "https://opengameart.org/sites/default/files/$name.ogg"
		mv "$cache/$name.part" "$cache/$name.ogg"
	done
	(cd "$cache" && shasum -a 256 -c - >/dev/null) <dragon/recordings.sha256
	python dragon/mix.py "$cache/monster-snarl-attack.ogg" "$cache/monster-snarls_0.ogg" ../src/audio/dragon.mp3
}

[[ $# -gt 0 ]] || { echo "Which one? all, or any of: ${everything[*]}" >&2 && exit 1; }
[[ $1 != all ]] || set -- "${everything[@]}"
for thing in "$@"; do
	[[ " ${everything[*]} " == *" $thing "* ]] || { echo "There is no $thing, only ${everything[*]}." >&2 && exit 1; }
done
for thing in "$@"; do
	SECONDS=0
	cache=$PWD/.cache/$thing
	mkdir -p "$cache"
	"make_$thing"
	echo "$thing: done after $SECONDS s"
done
