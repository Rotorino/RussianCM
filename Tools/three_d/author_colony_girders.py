"""Build the placed wall girder stages from their painted crown and elevation."""
import json
from hashlib import sha256

from PIL import Image
import yaml

import build_models as bm
from author_colony_platforms import opaque_rects

OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_girders.yml'
ART = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/ColonyGirders'
RSI = '_RMC14/Structures/Walls/girder.rsi'


def main():
    models, surfaces, occupied, previous = [], {}, set(), {}
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        source = path.read_text(encoding='utf-8-sig')
        if 'atlasIndex:' not in source:
            continue
        for row in yaml.load(source, Loader=yaml.CSafeLoader):
            if row['type'] == 'cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path == OUTPUT:
                    previous[row['id']] = row['atlasIndex']
    slots = iter(i for i in range(19000, 20480) if i not in occupied)
    ART.mkdir(parents=True, exist_ok=True)
    folder = bm.resource_file(RSI)
    meta = json.loads((folder / 'meta.json').read_text(encoding='utf-8'))
    for proto, state, split in [('CMGirder', 'girder', 10), ('CMGirderReinforced', 'reinforced', 10),
                                ('RMCGirderDisplaced', 'displaced', 16)]:
        assert {'name': state} in meta['states']
        image = Image.open(folder / (state + '.png')).convert('RGBA')
        assert image.size == (32, 32)
        parts = []
        height = 2.35
        def box(label, low, high, crop, axis):
            uid = 'CMU3DGirderArt' + sha256(bytes(crop.size) + crop.tobytes()).hexdigest()[:20]
            if uid not in surfaces:
                crop.save(ART / (uid + '.png'))
                surfaces[uid] = dict(type='cmu3DSurface', id=uid,
                                     atlasIndex=previous[uid] if uid in previous else next(slots),
                                     texture=f'/Textures/CMU14/ThreeD/ColonyGirders/{uid}.png')
            vec = lambda xyz: ', '.join(f'{v:.7f}' for v in xyz)
            parts.append(dict(label=label, min=vec(low), max=vec(high), color='#FFFFFF', surface=uid,
                              surfaceAxis=axis))
        face = image.crop((0, split, 32, 32))
        for l, t, r, b, crop in opaque_rects(face):
            bottom = height * (1 - b / face.height)
            top = height * (1 - t / face.height)
            for side, y in [('south', -.44), ('north', .39)]:
                box(f'{side} frame {l}.{t}', (l/32-.5, y, bottom), (r/32-.5, y+.05, top), crop, 'XZ')
        for l, t, r, b, crop in opaque_rects(image.crop((0, 0, 32, split))):
            box(f'crown {l}.{t}', (l/32-.5, .44-.88*b/split, height),
                (r/32-.5, .44-.88*t/split, height+.06), crop, 'XY')
        models.append(dict(type='cmu3DModel', id='CMU3DColony'+proto, label=state+' wall girder', status='draft',
                           sourcePrototypes=[proto], referencePrototype=proto, referenceRsi=RSI, referenceState=state,
                           description='Original crown and exposed framed elevation, including source openings. '
                                       'North frame mirrors the exposed frame. Height and depth inferred.', parts=parts))
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()], sort_keys=False), encoding='utf-8')
    (ART / 'LICENSE.txt').write_text(f"{RSI}\n{meta['license']}\n{meta['copyright']}\n"
                                     "CMU adaptations crop the original crown and framed elevation.\n", encoding='utf-8')
    for model in bm.load_models(OUTPUT):
        assert bm.glb_bytes(model)[:4] == b'glTF'
    print(f'{len(models)} wall girder states, {len(surfaces)} original crops verified.')


if __name__ == '__main__':
    main()
