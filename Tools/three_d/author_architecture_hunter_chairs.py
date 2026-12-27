"""Author Hunter comfy chairs using the pinned RSI direction and placement offset."""
import argparse
from copy import deepcopy
import re

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes


def chair_parts(frame, facing, batch, state):
    # The stock elevation shows the cast pedestal below the padded seat.
    # South/north backs sit behind/in front of the seat. The side views
    # already locate the back on the appropriate side along X.
    foot = frame.getbbox()[3]
    back = {'South': (.12,.27), 'North': (-.27,-.12)}.get(facing,(-.22,.22))
    bands = [('padded back',0,14,*back), ('bolsters',14,18,-.21,.24),
             ('seat cushion',18,22,-.26,.25), ('base',22,29,-.17,.17),
             ('pedestal foot',29,foot,-.20,.20)]
    if state=='chair':
        bands = [('carved back',0,13,*back), ('arms',13,17,-.21,.24),
                 ('seat',17,22,-.26,.25), ('lower frame',22,foot,-.18,.18)]
    parts = []
    painted = Image.new('RGBA',frame.size)
    for label,top,bottom,front,rear in bands:
        for l,t,r,b,crop in opaque_rects(frame.crop((0,top,32,bottom))):
            painted.paste(crop,(l,t+top))
            parts.append(box(label,(l/32-.5,front,(foot-top-b)/32),
                             (r/32-.5,rear,(foot-top-t)/32),'#FFFFFF',
                             surface=batch.surface(crop),surfaceAxis='XZ'))
    assert painted.getchannel('A').tobytes()==frame.getchannel('A').tobytes()
    assert all(a==b for a,b in zip(painted.get_flattened_data(),frame.get_flattened_data()) if b[3])
    return parts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--nonfold',action='store_true')
    nonfold = parser.parse_args().nonfold
    batch = (SurfaceBatch('hunter_nonfold_chairs','HunterFixedChairs','CMU3DHunterFixedChairArt')
             if nonfold else SurfaceBatch('hunter_chairs','HunterComfyChairs','CMU3DHunterChairArt'))
    state = 'chair' if nonfold else 'comfychair'
    resolver = Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    maps = (bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip').glob('*.yml')
    prefix = 'CMUHunterShipPlacedCMChairNonFoldChair' if nonfold else 'CMUHunterShipPlacedCMChairComfyComfychair'
    refs = {v.decode() for p in maps for v in re.findall(rb'(?m)^- proto: ('+prefix.encode()+rb'\w+)\s*$',p.read_bytes())}
    source,models = Sources(),[]
    for ref in sorted(refs):
        components = component_map(resolver.resolve(ref))
        sprite = components['Sprite']
        facing = sprite['overrideDir']
        assert sprite['enableOverrideDir'] and sprite['noRot'] and components['Strap']['position']=='Stand'
        assert components['YautjaChairFacing']['direction']==facing
        assert sprite['layers']==[{'state':state}]
        rsi = sprite['sprite']
        direction = ('South','North','East','West').index(facing)
        parts = chair_parts(source.frame(rsi,state,direction),facing,batch,state)
        offset = sprite.get('offset','0, 0')
        models.append(dict(type='cmu3DModel',id=('CMU3DHunterFixedChair' if nonfold else 'CMU3DHunterChair')+ref.removeprefix(prefix),
            label=('Hunter chair' if nonfold else 'Hunter comfy chair'),status='draft',sourcePrototypes=[ref],referencePrototype=ref,
            referenceRsi=rsi,referenceState=state,referenceDirection=direction,sourceDirections=4,
            sourcePinnedFacing=True,sourceSpriteOffset=offset,groundOffset=offset,parts=parts,
            spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
            description=('Original carved seat and base silhouette. Seat and back depths are inferred.' if nonfold else
                         'Original directional upholstery and pedestal silhouette. Cushion and back depths are inferred.')))
        batch.credit(rsi,source.metadata[rsi])
    batch.write(models)


if __name__=='__main__':
    main()
