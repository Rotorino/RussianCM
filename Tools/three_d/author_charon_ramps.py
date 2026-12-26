"""Build Charon's multipart decorative stair from the eight ramp_multi frames."""
import json
from hashlib import sha256

import yaml
from PIL import Image

import build_models as bm
from author_colony_platforms import opaque_rects

RSI = 'CMU14/Structures/CharonsCrucible/perspective_stairs_ramp.rsi'
SHEET = 'cmu_map_charonramps.yml'
DIRECTIONS = ('South', 'North', 'East', 'West', 'SouthEast', 'SouthWest', 'NorthEast', 'NorthWest')


def main():
    source = bm.ROOT / 'Content.CMU/Resources/Textures' / RSI
    art = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/CharonRamps'
    art.mkdir(parents=True, exist_ok=True)
    meta = json.loads((source / 'meta.json').read_text(encoding='utf-8-sig'))
    assert meta['size'] == {'x': 32, 'y': 32}
    assert meta['states'] == [{'name': 'ramp_multi', 'directions': 8}]
    sprite = Image.open(source / 'ramp_multi.png').convert('RGBA')
    assert sprite.size == (96, 96)
    names = ['CMU3DCharonRamp' + direction for direction in DIRECTIONS]
    models, surfaces = [], {}
    for d, name in enumerate(names):
        x, y = 32 * (d % 3), 32 * (d // 3)
        parts = []
        # The saved north, east and northeast frames form one west-rising run.
        # The identical center frames do not convey an orientation by themselves.
        west = d in (1, 2, 4, 6)
        for col in range(4):
            strip = sprite.crop((x + col * 8, y, x + col * 8 + 8, y + 32))
            top = round((4 - col if west else col + 1) * .13, 3)
            for l, t, r, b, crop in opaque_rects(strip):
                key = 'CMU3DCharonTread' + sha256(bytes(crop.size) + crop.tobytes()).hexdigest()[:20]
                if key not in surfaces:
                    crop.save(art / (key + '.png'))
                    surfaces[key] = dict(type='cmu3DSurface', id=key, atlasIndex=53654 + len(surfaces),
                                         texture=f'/Textures/CMU14/ThreeD/CharonRamps/{key}.png')
                left, right = (col * 8 + l) / 32 - .5, (col * 8 + r) / 32 - .5
                near, far = .5 - b / 32, .5 - t / 32
                label = f'{col}.{l}.{t}'
                parts.append(dict(label='riser ' + label, min=f'{left},{near},0',
                                  max=f'{right},{far},{top-.012:.3f}', color='#353936'))
                parts.append(dict(label='tread ' + label, min=f'{left},{near},{top-.012:.3f}',
                                  max=f'{right},{far},{top}', color='#FFFFFF', surface=key, surfaceAxis='XY'))
        models.append(dict(type='cmu3DModel', id=name, label='Charon ramp ' + DIRECTIONS[d],
                           status='draft', sourcePrototypes=['CMUStairsRamp'] if not d else [],
                           referencePrototype='CMUStairsRamp', referenceRsi=RSI, referenceState='ramp_multi',
                           sourceDirections=8, referenceDirection=d, directionalModels=names,
                           useEntityRotation=True, yawOffset=(0, -180, -90, 90, -45, 45, -135, 135)[d],
                           description='Decorative relief inferred from the connected run. The map controls elevation.',
                           parts=parts))
    (bm.WORLD_SOURCE / SHEET).write_text(
        yaml.safe_dump([*models, *surfaces.values()], sort_keys=False, width=110), encoding='utf-8')
    (art / 'LICENSE.txt').write_text(
        f"{RSI}: {meta['license']}. {meta['copyright']}\nCropped for the eight Charon ramp poses.\n",
        encoding='utf-8')


if __name__ == '__main__':
    main()
