"""Build the deployed CMU black membrane wall from its 32-pixel stock sprite."""
import argparse
from pathlib import Path

from PIL import Image
import yaml

OWNER = 'CMUInflatableWallBlack'
RSI = 'CMU14/Structures/CM13/inflatable_black.rsi'
DEST = Path('Content.CMU/Resources/ThreeD/Prototypes/World/colony_inflatable_black.yml')
ROOT = Path(__file__).resolve().parents[2]


ART = 'Textures/CMU14/ThreeD/ColonyInflatable'
MID = 'CMU3DColonyBlackMembraneWall'
CAP_BASE = 2.34
HALF_DEPTH = .34


def author(source, destination, check=False):
    import hashlib
    from io import BytesIO
    import json

    folder = source / 'Content.CMU/Resources/Textures' / RSI
    out = destination / 'Content.CMU/Resources'
    meta = json.loads((folder / 'meta.json').read_text(encoding='utf-8-sig'))
    assert next(s for s in meta['states'] if s['name'] == 'wall') == {'name': 'wall'}
    image = Image.open(folder / 'wall.png').convert('RGBA')
    assert image.size == (32, 32)
    surfaces, parts = {}, []

    def put(path, raw):
        if check:
            if raw != path.read_bytes():
                raise ValueError(f'Outdated membrane asset {path}')
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)

    def panel(label, box, axis, low, high):
        tile = image.crop(box)
        assert tile.getchannel('A').getextrema() == (255, 255)
        uid = 'CMU3DMembrane' + hashlib.sha256(bytes(tile.size)+tile.tobytes()).hexdigest()[:18]
        if uid not in surfaces:
            data = BytesIO()
            tile.info.clear()
            tile.save(data, format='PNG')
            texture = f'{ART}/{uid}.png'
            put(out / texture, data.getvalue())
            surfaces[uid] = dict(type='cmu3DSurface', id=uid, atlasIndex=31818+len(surfaces),
                                 texture='/'+texture)
        def vec(v):
            return ', '.join(f'{n:.7f}' for n in v)
        parts.append(dict(label=label, min=vec(low), max=vec(high), color='#FFFFFF',
                          surface=uid, surfaceAxis=axis))

    # The three cells share narrow heat-sealed seams. Cut the crown from
    # the upper twelve rows and the front/rear faces from the lower twenty.
    columns = (0, 1, 10, 11, 12, 20, 21, 22, 31, 32)
    for left, right in zip(columns, columns[1:]):
        x0, x1 = left / 32 - .5, right / 32 - .5
        seam = right-left == 1
        center = left == 12
        for top, bottom in ((12, 14), (14, 22), (22, 23), (23, 25), (25, 31), (31, 32)):
            band = top in (12, 31) or top == 22 and not center
            depth = HALF_DEPTH - (.036 if seam else 0) - (.018 if band else 0)
            label = 'Welded edge' if seam else 'Recessed strap' if band else 'Inflated chamber'
            panel(label, (left, top, right, bottom), 'XZ',
                  (x0, -depth, CAP_BASE*(32-bottom)/20), (x1, depth, CAP_BASE*(32-top)/20))
        for top, bottom in ((0, 1), (1, 11), (11, 12)):
            if top == 0 and left in (0, 11, 20, 31):
                continue
            h = .045 if seam else .064 if top != 1 else .092
            panel('Top weld' if seam else 'Crown', (left, top, right, bottom), 'XY',
                  (x0, HALF_DEPTH*(1-bottom/6), CAP_BASE),
                  (x1, HALF_DEPTH*(1-top/6), CAP_BASE+h))

    m = dict(type='cmu3DModel', id=MID, label='Black inflatable wall', status='draft',
             sourcePrototypes=[OWNER], referencePrototype=OWNER, referenceRsi=RSI,
             referenceState='wall', sourceDirections=1,
             description='Deployed membrane with three chambers. Depth and height inferred from the source face and crown.',
             parts=parts)
    put(out / ART / 'LICENSE.txt', (meta['license']+'\n'+meta['copyright']+'\nSource: '+RSI+'/wall.png\n').encode())
    put(destination / DEST, yaml.safe_dump([m, *surfaces.values()], sort_keys=False, width=140).encode())


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true')
    author(ROOT, ROOT, cli.parse_args().check)
