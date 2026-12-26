"""Author the standard fence and three broken fence appearances from their mesh silhouettes."""
import json
import yaml

from PIL import Image
import build_models as bm
from author_colony_glazing import layer
from inventory import component_map, load_yaml
from layout import connected_parts

OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_fences.yml'
SOURCE = bm.ROOT / 'Resources/Prototypes/_RMC14/Entities/Structures/fence.yml'
NOTE = bm.ROOT / 'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_COLONY_FENCES.md'


def main():
    entities = {e['id']: e for e in load_yaml(SOURCE.read_text(encoding='utf-8-sig'))}
    models, credits = [], []
    for proto in ('CMFence', 'RMCFenceBroken', 'RMCFenceHybrisaBroken', 'RMCFenceHybrisaElectricBroken'):
        entry = entities[proto]
        components = component_map(entry)
        sprite = components['Sprite']
        smooth = components.get('IconSmooth') or component_map(entities[entry['parent']])['IconSmooth']
        base, rsi = smooth['base'], sprite['sprite']
        assert smooth['mode'] == 'CardinalFlags' and sprite['state'] == base + '0'
        folder = bm.resource_file(rsi)
        meta = json.loads((folder / 'meta.json').read_text(encoding='utf-8-sig'))
        states = {s['name']: s for s in meta['states']}
        for mask in range(16):
            state = base + str(mask)
            assert states[state].get('directions', 1) == 1 and 'delays' not in states[state]
            with Image.open(folder / (state + '.png')) as image:
                assert image.size == (32, 32)
        isolated = Image.open(folder / (base + '0.png')).convert('RGBA')
        straight = Image.open(folder / (base + '12.png')).convert('RGBA')
        parts = []
        for name, start, end, rows, depth in (
            ('top wire and shoulder', 0, 12, 5, .055), ('mesh', 12, 27, 8, .017), ('foot', 27, 32, 3, .06),
        ):
            parts += layer(name, straight.crop((0, start, 32, end)), 12, rows, -.5, .5,
                           (32-end)/24, (32-start)/24, depth)
        for name, x, flag in [('west post', 0, 8), ('east post', 27, 4)]:
            parts += layer(name, isolated.crop((x, 0, x+5, 32)), 2, 8, x/32-.5, (x+5)/32-.5,
                           0, 32/24, .079, omit=flag)
        model = dict(type='cmu3DModel', id='CMU3DColony' + proto, label=entry.get('name', 'broken fence'),
                     status='draft', sourcePrototypes=[proto], referencePrototype=proto, referenceRsi=rsi,
                     referenceState=base + '0', connectToNeighbours=True, parts=parts,
                     description='Open mesh fence with a thin wire field and raised end posts. Mesh positions use '
                     'the source alpha silhouette. Height and depth are inferred. See SOURCES_COLONY_FENCES.md.')
        checked = bm.validate_model(model)
        for mask in range(16):
            pose = connected_parts(checked['parts'], mask)
            assert pose and all(a < b for p in pose for a, b in zip(p['min'], p['max']))
        models.append(model)
        credits.append(f"- `{proto}` uses `{rsi}`, states `{base}0` through `{base}15`. "
                       f"{meta['license']}. {meta['copyright']}")
    # The south sprite and prototype collider run north-south. The east
    # directional frame exposes five separate pickets and three crossrails.
    rsi = 'Structures/Walls/wooden_fence.rsi'
    folder = bm.resource_file(rsi)
    meta = json.loads((folder / 'meta.json').read_text(encoding='utf-8-sig'))
    state = next(s for s in meta['states'] if s['name'] == 'straight')
    assert state['directions'] == 4 and 'delays' not in state
    proto = next(e for e in load_yaml((bm.ROOT / 'Resources/Prototypes/Entities/Structures/Walls/fence_wood.yml')
                                      .read_text(encoding='utf-8-sig')) if e.get('id') == 'FenceWoodHighStraight')
    assert component_map(proto)['Fixtures']['fixtures']['fix1']['shape']['bounds'] == '-0.10,-0.5,0.10,0.5'
    east = Image.open(folder / 'straight.png').convert('RGBA').crop((0,32,32,64))
    silhouette = Image.new('L', east.size)
    parts = []
    for name, rect, x0, x1 in [
        *((f'picket {i}', (l,2,r,31), -.05,.065) for i,(l,r) in enumerate(((1,6),(7,13),(14,19),(20,25),(26,32)))),
        *((f'crossrail {t}', (0,t,32,b), -.095,-.05) for t,b in ((4,8),(14,18),(24,31))),
    ]:
        l,t,r,b = rect
        silhouette.paste(255,rect)
        rgb = max(east.crop(rect).getcolors(),key=lambda item:item[0])[1][:3]
        parts.append(dict(label=name, min=f'{x0}, {0.5-r/32}, {(31-b)/20}',
                          max=f'{x1}, {0.5-l/32}, {(31-t)/20}', color='#%02X%02X%02X' % rgb))
    assert silhouette.tobytes() == east.getchannel('A').point(lambda a: 255 if a else 0).tobytes()
    models.append(dict(type='cmu3DModel',id='CMU3DHighTimberFence',label='High wooden fence',
                       status='draft',sourcePrototypes=['FenceWoodHighStraight'],referencePrototype='FenceWoodHighStraight',
                       referenceRsi=rsi,referenceState='straight',sourceDirections=4,parts=parts,
                       description='Five spaced pickets on three inset rails. East elevation matches the source '
                                   'alpha silhouette, aligned to the north-south fixture. Height and depth inferred.'))
    credits.append(f"- `FenceWoodHighStraight` uses `{rsi}`, four-direction state `straight`. "
                   f"{meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump(models, sort_keys=False, width=110), encoding='utf-8')
    for model in bm.load_models(OUTPUT):
        assert bm.glb_bytes(model)[:4] == b'glTF'
    NOTE.write_text('# Connected fence assemblies\n\n' + '\n'.join(credits) +
                    '\n\nThe connected mesh is sampled from the east–west source. A separate pair of deeper '
                    'posts follows the isolated shape. The broken prototypes use their own torn-wire silhouettes. '
                    'Transparent samples leave physical openings. Mesh height is 1.33 tiles and timber height '
                    'is 1.45 tiles. Heights and depths are inferred.\n',
                    encoding='utf-8')
    print([(m['id'], len(m['parts'])) for m in models])


if __name__ == '__main__':
    main()
