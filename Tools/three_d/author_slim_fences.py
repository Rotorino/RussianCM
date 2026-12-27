"""Build tinted slim chainlink panels using the colony renderer's connected half panels."""
import json

from PIL import Image
import yaml

import build_models as bm
from author_colony_glazing import layer
from inventory import component_map, load_yaml
from layout import connected_parts


BASE = 'Resources/Prototypes/_RMC14/Entities/Structures/fence.yml'
SLIM = 'Content.CMU/Resources/Prototypes/CMU14/Entities/Structures/CM13/colony_machinery.yml'
RSI = 'CMU14/Structures/CM13/fence_slim.rsi'
VARIANTS = (
    ('CMUFenceSlimBlue', 'CMFence', 'Slim blue fence', 18, 7),
    ('CMUFenceSlimBlueBroken', 'RMCFenceBroken', 'Broken slim blue fence', 22, 11),
)


def build(root, destination):
    entities = {}
    for path in (BASE, SLIM):
        for entry in load_yaml((root / path).read_text(encoding='utf-8-sig')):
            if entry.get('type') == 'entity':
                entities[entry['id']] = entry
    folder = root / 'Content.CMU/Resources/Textures' / RSI
    info = json.loads((folder / 'meta.json').read_text(encoding='utf-8-sig'))
    states = {row['name']: row for row in info['states']}
    models = []
    for owner, parent, label, cols, rows in VARIANTS:
        entry = entities[owner]
        assert entry['parent'] == parent
        sprite = component_map(entry)['Sprite']
        smooth = component_map(entities[parent])['IconSmooth']
        assert smooth['mode'] == 'CardinalFlags' and smooth['key'] == 'fences'
        base = smooth['base']
        assert sprite['sprite'] == RSI and sprite['state'] == base + '0'
        tint = sprite['color'].upper()
        assert tint == '#8D93A1'
        for i in range(16):
            frame = states[base + str(i)]
            assert frame.get('directions', 1) == 1 and 'delays' not in frame
            with Image.open(folder / (frame['name'] + '.png')) as image:
                assert image.size == (32, 32)
        isolated = Image.open(folder / (base + '0.png')).convert('RGBA')
        straight = Image.open(folder / (base + '12.png')).convert('RGBA')
        parts = []
        for name, top, bottom, width, height, depth in (
            ('wire and rail', 0, 11, 12, 6, .055),
            ('mesh', 11, 28, cols, rows, .017),
            ('foot', 28, 32, 12, 3, .060),
        ):
            parts.extend(layer(name, straight.crop((0, top, 32, bottom)), width, height,
                               -.5, .5, (32-bottom)/24, (32-top)/24, depth))
        for side, x, flag in [('west', 0, 8), ('east', 28, 4)]:
            parts.extend(layer(side + ' post', isolated.crop((x, 0, x+4, 32)), 2, 8,
                               x/32-.5, (x+4)/32-.5, 0, 32/24, .079, omit=flag))
        channels = bytes.fromhex(tint[1:])
        for part in parts:
            red, green, blue, alpha = bytes.fromhex(part['color'][1:])
            rgb = [round(c * t / 255) for c, t in zip((red, green, blue), channels)]
            part['color'] = '#' + bytes([*rgb, alpha]).hex().upper()
        model = dict(type='cmu3DModel', id='CMU3DColony' + owner, label=label,
                     status='draft', sourcePrototypes=[owner], referencePrototype=owner,
                     referenceRsi=RSI, referenceState=base + '0',
                     referenceTint=tint, bakedSpriteTint=tint, connectToNeighbours=True,
                     description='Sampled wire and rails from the slim fence. The end posts disappear at connected edges. Height and depth are inferred.',
                     parts=parts)
        verified = bm.validate_model(model)
        for mask in range(16):
            pose = connected_parts(verified['parts'], mask)
            assert pose and all(a < b for p in pose for a, b in zip(p['min'], p['max']))
            assert all(-.5 <= p['min'][i] < p['max'][i] <= .5 for p in pose for i in (0, 1))
        models.append(model)
    resources = destination / 'Content.CMU/Resources'
    path = resources / 'ThreeD/Prototypes/World/colony_architecture_slim_fences.yml'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(models, sort_keys=False, width=110), encoding='utf-8')
    note = resources / 'Models/CMU14/Garrison/SOURCES_SLIM_FENCES.md'
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text('# Slim fence artwork\n\nThe blue and damaged panels use the source tint from '
                    + SLIM + '. The mesh and end posts sample states 12 and 0 from `' + RSI
                    + '` for each fence. The other junctions use rotated and trimmed geometry. '
                    + info['license'] + '. ' + info['copyright'] + '\n', encoding='utf-8')


if __name__ == '__main__':
    build(bm.ROOT, bm.ROOT)
