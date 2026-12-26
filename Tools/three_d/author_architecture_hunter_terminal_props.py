"""Model the two saved hand props on the main-deck side supply tables."""
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_shelf_equipment import profile
from author_architecture_hunter_side_terminals import targets
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    peers = {n['prototype'] for r,h in targets() for n in r['neighbors']['pivot']
             if n['uid'] in (202199,202340)}
    sprites = {p['id']:p['sprite'] for p in catalog['prototypes'] if p['id'] in peers}
    assert len(sprites)==2
    art = Sources()
    batch = SurfaceBatch('hunter_terminal_props','HunterTerminalProps','CMU3DHunterTerminalPropArt')
    models = []
    for ref,sprite in sorted(sprites.items()):
        src = sprite['sprite']
        layer, = sprite['layers']
        state = layer['state']
        assert layer=={'state':state} and sprite['overrideDir']=='South'
        image = np.array(art.frame(src,state))
        edge,center = {'communicator':(1,3),'screwdriver':(.75,2)}[state]
        height = profile(image,edge,center)
        parts = []
        for z in np.unique(height[image[:,:,3]>0]):
            patch = image.copy()
            patch[height!=z]=0
            for l,t,r,b,crop in opaque_rects(Image.fromarray(patch)):
                parts.append(box(state,((l-16)/32,(16-b)/32,0),((r-16)/32,(16-t)/32,z),
                                 '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
        dx,dy = (round(32*float(v))/32 for v in sprite['offset'].split(','))
        models.append(dict(type='cmu3DModel',id='CMU3DHunterTerminal'+state.title(),
                           label='Hunter supply table '+state,status='draft',sourcePrototypes=[ref],
                           referencePrototype=ref,referenceRsi=src,referenceState=state,referenceDirection=0,
                           sourceDirections=1,sourcePinnedFacing=True,sourceSpriteOffset=sprite['offset'],
                           groundOffset=f'{dx},{dy}',placement='surface',parts=parts,
                           spriteStates={state:dict(delays=[1],frames=[dict(parts=parts)])},
                           description='The saved item follows its source offset and the current supporting surface. Rounded thickness is inferred.'))
        batch.credit(src,art.metadata[src])
    batch.write(models)


if __name__=='__main__':
    main()
