"""CMU14 - Build Charon's decorative stair poses from the placed temple sprite sheets."""
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image
import yaml

from author_colony_platforms import opaque_rects

ROOT = Path(__file__).resolve().parents[2]
RSI = 'CMU14/Structures/CharonsCrucible/stairs_temple.rsi'
BASE = 'CMUStairsEngineerTemple'
STATES = {'': 'rock_stairs', 'End': 'rock_stairs_end',
          'VerticalMiddle': 'rock_stairs_vertical_middle',
          'VerticalRailEnd': 'rock_stairs_vertical_rail_end'}
POSES = ('South', 'North', 'East', 'West')
ART = Path('Content.CMU/Resources/Textures/CMU14/ThreeD/CharonTemple')
WORLD = Path('Content.CMU/Resources/ThreeD/Prototypes/World')
OUTPUT = WORLD / 'cmu_charon_temple_stairs.yml'


def strips(suffix, pose):
    # The two end rails of a flight have different sprite directions.
    # Read the tread axis from the artwork before separating off the rails.
    if suffix.startswith('Vertical'):
        north = pose in (0, 1)
        bounds = (0, 12, 17, 22, 27, 32) if north else (0, 8, 15, 22, 29, 32)
        spans = [(0, 32, False)]
        if suffix == 'VerticalRailEnd':
            spans = ([(0, 7, True), (7, 32, False)] if pose in (0, 3)
                     else [(0, 25, False), (25, 32, True)])
        for x0, x1, rail in spans:
            for i, (y0, y1) in enumerate(zip(bounds, bounds[1:])):
                step = 4 - max(0, i - 1) if north else min(4, i + 1)
                yield (x0, y0, x1, y1), step, rail
    else:
        west = pose in (0, 2)
        bounds = (0, 12, 17, 22, 27, 32) if west else (0, 5, 10, 15, 20, 32)
        spans = [(0, 32, False)]
        if not suffix and pose in (0, 1):
            spans = [(0, 7, True), (7, 32, False)]
        if suffix == 'End' and pose in (2, 3):
            spans = [(0, 25, False), (25, 32, True)]
        for y0, y1, rail in spans:
            for i, (x0, x1) in enumerate(zip(bounds, bounds[1:])):
                step = 4 - max(0, i - 1) if west else min(4, i + 1)
                yield (x0, y0, x1, y1), step, rail or i == (0 if west else 4)


def build(source, destination, slots):
    art = destination / ART
    art.mkdir(parents=True, exist_ok=True)
    path = source / 'Content.CMU/Resources/Textures' / RSI
    meta = json.loads((path / 'meta.json').read_bytes())
    assert meta['size'] == {'x': 32, 'y': 32}
    models, surfaces = [], {}
    for suffix, state in STATES.items():
        assert {'name': state, 'directions': 4} in meta['states']
        sheet = Image.open(path / (state + '.png')).convert('RGBA')
        assert sheet.size == (64, 64)
        ids = ['CMU3DCharonTemple' + (suffix or 'Tread') + pose for pose in POSES]
        for index, name in enumerate(ids):
            x, y = index % 2 * 32, index // 2 * 32
            frame = sheet.crop((x, y, x+32, y+32))
            parts = []
            for box, step, rail in strips(suffix, index):
                for left, top, right, bottom, crop in opaque_rects(frame.crop(box)):
                    uid = 'CMU3DTempleStone' + sha256(bytes(crop.size) + crop.tobytes()).hexdigest()[:20]
                    if uid not in surfaces:
                        crop.save(art / (uid + '.png'))
                        surfaces[uid] = dict(type='cmu3DSurface', id=uid, atlasIndex=next(slots),
                                             texture=f'/Textures/CMU14/ThreeD/CharonTemple/{uid}.png')
                    x0, x1 = [(box[0]+v)/32-.5 for v in (left, right)]
                    y0, y1 = [.5-(box[1]+v)/32 for v in (bottom, top)]
                    # Same visual rise as other four-step colony stairs. No physical height component.
                    z = .13 * step + (.18 if rail else 0)
                    color = max(crop.getcolors(64), key=lambda item: item[0])[1]
                    label = ('rail' if rail else 'step') + f' {step}.{len(parts)//2}'
                    parts.extend([
                        dict(label=label + ' stone', min=f'{x0},{y0},0', max=f'{x1},{y1},{z-.012:.3f}',
                             color='#%02X%02X%02X' % color[:3]),
                        dict(label=label + ' cap', min=f'{x0},{y0},{z-.012:.3f}', max=f'{x1},{y1},{z:.3f}',
                             color='#FFFFFF', surface=uid, surfaceAxis='XY'),
                    ])
            assert 0 < len(parts) <= 128
            models.append(dict(type='cmu3DModel', id=name, label='Charon temple stair ' + (suffix or 'tread') + ' ' + POSES[index],
                               status='draft', sourcePrototypes=[] if index else [BASE + suffix],
                               referencePrototype=BASE + suffix, referenceRsi=RSI, referenceState=state,
                               sourceDirections=4, useEntityRotation=True, directionalModels=ids,
                               referenceDirection=index, yawOffset=(0,-180,-90,90)[index], parts=parts,
                               description='Four stone steps with the original temple artwork. Rise, rail height and uphill side are inferred.'))
    (art / 'LICENSE.txt').write_text(f"{RSI}: {meta['license']}. {meta['copyright']}\n", encoding='utf8')
    (destination / WORLD).mkdir(parents=True, exist_ok=True)
    (destination / OUTPUT).write_text(yaml.safe_dump([*models, *surfaces.values()], sort_keys=False, width=116), encoding='utf8')
    return models, surfaces


if __name__ == '__main__':
    occupied = set()
    for file in (ROOT / WORLD.parent).rglob('*.yml'):
        if file == ROOT / OUTPUT:
            continue
        for row in yaml.load(file.read_bytes(), Loader=yaml.CSafeLoader) or []:
            if 'atlasIndex' in row:
                occupied.add(row['atlasIndex'])
    available = (n for n in range(32734, 65536) if n not in occupied)
    models, surfaces = build(ROOT, ROOT, available)
    print(f'{len(models)} temple stair poses, {len(surfaces)} tread and rail surfaces')
