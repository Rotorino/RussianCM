"""CMU14 - additional dropped bags using the carrybag generator and storage layers."""
import copy
import hashlib
import json
from pathlib import Path

import yaml
from PIL import Image

from author_map_carrybags import geometry
from surfaces import png_bytes

HERE = Path(__file__).resolve().parent
FIRST = 61155


def build(project, output):
    resources = output / 'Content.CMU/Resources'
    world = resources / 'ThreeD/Prototypes/World'
    art = resources / 'Textures/CMU14/ThreeD/FieldBags'
    world.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    models, textures, seen = [], [], {}

    def surface(image):
        key = image.size, image.tobytes()
        if key not in seen:
            slot = FIRST + len(textures)
            alpha = image.getchannel('A').getextrema()[0] < 255
            prefix = 'CMU3DPortableAlpha' if alpha else 'CMU3DBagArt'
            sid = prefix + str(slot)
            file = art / (sid + '.png')
            file.write_bytes(png_bytes(image))
            textures.append(dict(type='cmu3DSurface', id=sid, atlasIndex=slot,
                                 texture='/' + file.relative_to(resources).as_posix()))
            seen[key] = sid
        return seen[key]

    class Crops:
        @staticmethod
        def crop(_key, image, rect):
            return surface(image.crop(rect))

    pool = Crops()
    for owner, record in json.loads((HERE / 'field_bags.json').read_bytes()).items():
        folder = project / record['folder']
        for file, digest in record['hashes'].items():
            if hashlib.sha256((folder / file).read_bytes()).hexdigest() != digest:
                raise ValueError((owner, file))
        meta = json.loads((folder / 'meta.json').read_bytes())
        poses = {}
        with Image.open(folder / 'icon.png') as original:
            body = original.convert('RGBA')
        for state in ('icon', 'open', 'closed'):
            info, = [v for v in meta['states'] if v['name'] == state]
            if info.get('directions', 1) != 1 or info.get('delays', [[1]]) != [[1]]:
                raise ValueError((owner, info))
            frame = body.copy()
            if state != 'icon':
                with Image.open(folder / (state+'.png')) as overlay:
                    frame.alpha_composite(overlay.convert('RGBA'))
            if frame.size != (32, 32):
                raise ValueError((owner, frame.size))
            # Empty overlays leave the dropped silhouette unchanged, including its depth.
            profile = 'icon' if frame.tobytes() == body.tobytes() else state
            parts = geometry(pool, owner, profile, 0, frame)
            for part in parts:
                for key in ('min', 'max'):
                    part[key] = ','.join(format(v, '.8g') for v in part[key])
            poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
        models.append(dict(type='cmu3DModel', id='CMU3DMapCarryBag'+owner, status='draft',
                           label=record['label'], referencePrototype=record['prototype'],
                           sourcePrototypes=[owner] if record['prototype'] == owner else [],
                           referenceRsi=record['rsi'], referenceState='icon', sourceDirections=1,
                           sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                           placement='surface', parts=copy.deepcopy(poses['icon']['frames'][0]['parts']),
                           spriteStates=poses, description='Original bag layers. See SOURCES_FIELD_BAGS.md.'))
    if FIRST + len(textures) > 65536:
        raise ValueError('Surface index limit')
    for name, data in [('cmu_field_bags', models), ('cmu_field_bags_art', textures)]:
        (world / (name + '.yml')).write_bytes(yaml.safe_dump(data, sort_keys=False, width=112).encode())
    return models, textures


if __name__ == '__main__':
    root = HERE.parents[1]
    build(root, root)
