"""CMU14 colony floodlight, with the two single-layer breaker poses."""
import argparse
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from PIL import Image
import yaml


RSI = 'CMU14/Structures/CM13/colony_floodlight.rsi'
ART = 'Textures/CMU14/ThreeD/ColonyFloodlight'
OWNER = 'CMUColonyFloodlight'


def author(source, destination, check=False):
    resource = source / 'Content.CMU/Resources/Textures' / RSI
    out = destination / 'Content.CMU/Resources'
    meta = json.loads((resource / 'meta.json').read_text(encoding='utf-8-sig'))
    assert meta['size'] == {'x': 32, 'y': 64}
    surfaces = {}
    poses = {}

    def write(path, data):
        if check:
            if path.read_bytes() != data:
                raise ValueError(f'Outdated floodlight asset {path}')
            return
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)

    def face(tile):
        key = 'CMU3DFloodlight' + sha256(bytes(tile.size) + tile.tobytes()).hexdigest()[:18]
        if key not in surfaces:
            path = f'{ART}/{key}.png'
            data = BytesIO()
            tile.save(data, format='PNG')
            write(out / path, data.getvalue())
            surfaces[key] = dict(type='cmu3DSurface', id=key, atlasIndex=31781+len(surfaces),
                                 texture='/'+path)
        return key

    for state in ['off', 'on']:
        im = Image.open(resource / (state + '.png')).convert('RGBA')
        assert im.size == (32, 64) and im.getbbox() == (2, 17, 29, 62)
        parts = []

        def panel(label, x0, top, x1, bottom, front, back):
            box = im.crop((x0, top, x1, bottom))
            assert box.getchannel('A').getextrema() == (255, 255)
            parts.append(dict(label=label, min=f'{(x0-16)/32}, {front}, {(62-bottom)/32}',
                              max=f'{(x1-16)/32}, {back}, {(62-top)/32}',
                              color='#FFFFFF', surface=face(box), surfaceAxis='XZ'))

        panel('Top shield', 8, 17, 23, 20, -.149, .137)
        panel('Rear housing', 8, 20, 23, 25, -.118, .195)
        panel('Reflector lip', 8, 25, 23, 27, -.177, .126)
        panel('Lens rim', 8, 27, 23, 28, -.156, .124)
        panel('Lower rim', 8, 32, 23, 33, -.156, .124)
        panel('Bracket', 9, 33, 22, 34, -.089, .114)
        for left, right in [(8, 10), (15, 16), (21, 23)]:
            panel('Lamp divider', left, 28, right, 32, -.156, .124)
        for left in [10, 16]:
            panel('Flood lens', left, 28, left+5, 32, -.142, .103)
        for left in (4, 23):
            panel('Side housing', left, 19, left+4, 27, -.093, .092)
            panel('Hinge', left, 27, left+4, 30, -.125, .119)
        for start, end in [(5, 8), (23, 26)]:
            panel('Curved hinge', start, 30, end, 32, -.094, .095)
        for start in (6, 23):
            panel('Hinge return', start, 32, start+2, 33, -.057, .062)
        for left, right, depth in [(13, 14, .046), (14, 17, .078), (17, 18, .046)]:
            panel('Upper post', left, 34, right, 43, -depth, depth)
        panel('Post collar', 12, 43, 19, 44, -.105, .105)
        panel('Swivel joint', 11, 44, 20, 51, -.165, .154)
        for left, right in [(2, 4), (27, 29)]:
            panel('End cap', left, 45, right, 52, -.122, .113)
        for left, right in [(4, 10), (21, 27)]:
            panel('Cross brace', left, 45, right, 52, -.081, .081)
        for left in (10, 20):
            panel('Brace clamp', left, 45, left+1, 51, -.114, .115)
        panel('Joint return', 12, 51, 19, 52, -.117, .117)
        panel('Lower neck', 13, 52, 18, 53, -.08, .08)
        panel('Lower post', 12, 53, 19, 57, -.11, .11)
        panel('Foot collar', 12, 57, 19, 59, -.135, .135)
        panel('Pedestal', 12, 59, 19, 62, -.16, .16)
        poses[state] = dict(delays=[1], frames=[dict(parts=parts)])

    model = dict(type='cmu3DModel', id='CMU3DColonyFloodlight', label='Colony floodlight',
                 status='draft', sourcePrototypes=[OWNER], referencePrototype=OWNER,
                 referenceRsi=RSI, referenceState='off', sourceDirections=1,
                 sourceSpriteOffset='0,0.5', groundOffset='0,0.0625', useEntityRotation=False,
                 spriteStates=poses, parts=deepcopy(poses['off']['frames'][0]['parts']),
                 description='Source light and breaker artwork. The housing depths and backs are inferred. '
                             'The existing light component controls illumination.')
    write(out / 'ThreeD/Prototypes/World/colony_floodlight.yml',
          yaml.safe_dump([model, *surfaces.values()], sort_keys=False, width=110).encode())
    write(out / ART / 'LICENSE.txt',
          (RSI + '\n' + meta['license'] + '\n' + meta['copyright'] + '\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    root = Path(__file__).resolve().parents[2]
    author(root, root, parser.parse_args().check)
