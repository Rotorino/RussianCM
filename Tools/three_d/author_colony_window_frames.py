"""Reconstruct the exposed sills and carriers of the empty colony window frames."""
import json

from PIL import Image
import yaml

import build_models as bm
from author_colony_glazing import layer
from inventory import Resolver, component_map, load_prototypes
from layout import connected_parts

OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_window_frames.yml'
SUFFIXES = ('Wood','SolarisReinforced','Colony','StrataReinforced','Kutjevo','Solaris','Shiva',
            'CorsatReinforced','KutjevoReinforced','Hangar')


def main():
    kinds, _, _ = load_prototypes(bm.ROOT, include_art=False)
    resolver = Resolver(kinds['entity'])
    models, credits = [], []
    for name in SUFFIXES:
        uid = 'RMCWindowFrame' + name
        c = component_map(resolver.resolve(uid))
        s, smooth = c['Sprite'], c['IconSmooth']
        assert smooth['mode'] == 'CardinalFlags'
        rsi, base = s['sprite'], smooth['base']
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        assert all({'name': base + str(i)} in meta['states'] for i in range(16))
        for i in range(16):
            image = Image.open(folder/(base+str(i)+'.png')).convert('RGBA')
            assert image.size == (32,32) and image.getbbox()
        joined = Image.open(folder/(base+'12.png')).convert('RGBA')
        isolated = Image.open(folder/(base+'0.png')).convert('RGBA')
        # Keep source transparency above the low sill. Some frames have narrow
        # uprights above this row, so they are sampled across the full width.
        sill = 22
        height = 2.6
        rail = height * (32-sill)/32
        parts = layer('sill',joined.crop((0,sill,32,32)),16,5,-.5,.5,0,rail,.15)
        parts += layer('frame',joined.crop((0,0,32,sill)),16,11,-.5,.5,rail,height,.105)
        for x,flag in [(0,8),(28,4)]:
            parts += layer('free end',isolated.crop((x,0,x+4,sill)),2,11,x/32-.5,(x+4)/32-.5,
                           rail,height,.14,omit=flag)
        model = dict(type='cmu3DModel',id='CMU3DColonyFrame'+name,label=name+' empty window frame',
                     status='draft',sourcePrototypes=[uid],referencePrototype=uid,referenceRsi=rsi,
                     referenceState=base+'0',connectToNeighbours=True,parts=parts,
                     description='Source-coloured sill and free ends retain the open space above the frame. '
                                 'Depth and height inferred. See SOURCES_COLONY_WINDOW_FRAMES.md.')
        validated = bm.validate_model(model)
        for mask in range(16):
            assert connected_parts(validated['parts'],mask)
        models.append(model)
        credits.append(f"- `{uid}` uses `{rsi}`, states `{base}0` through `{base}15`. "
                       f"{meta['license']}. {meta['copyright']}")
    OUTPUT.write_text(yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')
    for model in bm.load_models(OUTPUT):
        assert bm.glb_bytes(model)[:4] == b'glTF'
    note = bm.ROOT/'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_COLONY_WINDOW_FRAMES.md'
    note.write_text('# Empty window frames\n\n'+'\n'.join(credits)+'\n',encoding='utf-8')
    print(f'{len(models)} empty window frames, {16*len(models)} source states.')


if __name__ == '__main__':
    main()
