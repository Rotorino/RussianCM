"""Fit the existing Hunter control display to the joined main-deck table ends."""
import json
from pathlib import Path

import yaml
from PIL import Image

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_ship_hulls import box


def upright_frame(parts, recessed_edge):
    # The housings sit behind the operator controls. A recess at the west
    # edge accommodates the one-pixel overlap with the neighboring case.
    feet = [box('table foot', (x,-.37,0), (x+.125,-.08,.06), '#353239') for x in (-.34,.215)]
    result = list(feet)
    for part in parts:
        if 'surface' not in part:
            continue
        l,b,_ = scene.finite_vector(part['min'],3)
        r,t,_ = scene.finite_vector(part['max'],3)
        front = -.25 if part['label']=='key panel' else -.20
        back = .015
        if recessed_edge and l == -.5:
            front, back = .015, .048
        result.append(box(part['label'], (l,front,.56+b), (r,back,.56+t), '#FFFFFF',
                          surface=part['surface'],surfaceAxis='XZ'))
    return dict(parts=result)


def main():
    survey = json.loads((GENERATED/'architecture-hunter-overwatch-tables.json').read_bytes())
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites = {p['id']:p.get('sprite') for p in catalog['prototypes']}
    source = bm.WORLD_SOURCE/'colony_architecture_hunter_reactor_desk.yml'
    reactor, = (m for _,group in bm.model_files(source) for m in group if m['type']=='cmu3DModel')
    stock = reactor['spriteStates']['overwatch']
    groups = {}
    for site in survey['placements']:
        sprite = sprites[site['prototype']]
        groups.setdefault((sprite['sprite'],sprite['offset']),[]).append(site['prototype'])
    models = []
    source_textures = bm.ROOT/'Content.CMU/Resources/Textures'
    for (rsi,offset), refs in groups.items():
        # Reuse the reactor's registered surface prototypes only if the
        # candidate RSI has identical artwork and timing for the whole state.
        original = source_textures/reactor['referenceRsi']
        candidate = source_textures/rsi
        with Image.open(original/'overwatch.png') as first, Image.open(candidate/'overwatch.png') as second:
            assert first.size==second.size and first.convert('RGBA').tobytes()==second.convert('RGBA').tobytes()
        meta = next(s for s in json.loads((candidate/'meta.json').read_bytes())['states'] if s['name']=='overwatch')
        assert meta['delays']==[stock['delays']]
        x,y = scene.finite_vector(offset)
        right = x<0
        label = 'WestReturn' if right else 'Flight' if 'FlightConsole' in refs[0] else 'Port'
        frames = [upright_frame(f['parts'],right) for f in stock['frames']]
        models.append(dict(type='cmu3DModel', id='CMU3DHunterOverwatchTable'+label, label='Hunter table control console',
                           status='draft', sourcePrototypes=refs, referencePrototype=refs[0], referenceRsi=rsi,
                           referenceState='overwatch', sourceDirections=1, referenceDirection=0, sourcePinnedFacing=True,
                           sourceSpriteOffset=offset, groundOffset=f'{round(x*32)/32},{round(y*32)/32}', placement='surface',
                           parts=frames[0]['parts'],spriteStates={'overwatch':dict(frames=frames,delays=stock['delays'])},
                           description='Control case over the saved reinforced table. The upright case depth, foot spacing and one-pixel edge return are inferred.'))
    assert len(models)==3 and sum(len(m['sourcePrototypes']) for m in models)==4
    target = bm.WORLD_SOURCE/'colony_architecture_hunter_overwatch_tables.yml'
    target.write_text(yaml.safe_dump(models,sort_keys=False,width=110), encoding='utf-8')


if __name__=='__main__':
    main()
