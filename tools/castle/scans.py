"""Downloads the scans for the castle from Poly Haven, all of them CC0. Files that are already complete are kept.

Usage: scans.py FOLDER
"""
import hashlib
import json
import shutil
import sys
import urllib.request
from pathlib import Path

#: The pictures that `tiles.py` reads.
TEXTURES = {
    'medieval_blocks_03': ('Diffuse',),
    'mossy_rock': ('nor_gl',),
    'rock_face_03': ('Diffuse', 'AO', 'Displacement', 'nor_gl'),
    'roof_slates_03': ('Diffuse', 'AO', 'nor_gl'),
}
#: For `land.py` and `sprites.py`.
MODELS = ('coastal_cliff_04', 'namaqualand_cliff_02', 'fir_tree_01', 'pine_tree_01')


def ask(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'scans/1.0'}), timeout=60)


def is_whole(path, md5):
    if not path.exists():
        return False
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'md5').hexdigest() == md5


def load(folder, path, file):
    target = (folder / path).resolve()
    if not target.is_relative_to(folder):
        raise ValueError(f'{path} leads out of {folder}')
    if is_whole(target, file['md5']):
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + '.part')
    with ask(file['url']) as answer, part.open('wb') as out:
        shutil.copyfileobj(answer, out)
    if not is_whole(part, file['md5']):
        raise OSError(f'{file["url"]} arrived broken')
    part.rename(target)
    print('loaded', path, flush=True)


if __name__ == '__main__':
    root = Path(sys.argv[1]).resolve()
    for name in (*TEXTURES, *MODELS):
        with ask(f'https://api.polyhaven.com/files/{name}') as answer:
            files = json.load(answer)
        if name in MODELS:
            model = files['gltf']['2k']['gltf']
            wanted = {f'{name}_2k.gltf': model, **model['include']}
        else:
            pictures = [files[kind]['2k']['jpg'] for kind in TEXTURES[name]]
            wanted = {picture['url'].rsplit('/', 1)[1]: picture for picture in pictures}
        for path, file in wanted.items():
            load(root / name, path, file)
