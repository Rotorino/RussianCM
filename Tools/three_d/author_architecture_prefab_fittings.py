"""Reconstruct prefab roof vents, solar modules, stacks, poles and antennas from the stock frames."""
import json
import numpy as np
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from build_models import ROOT


def parts_for(batch,frame,state):
    x0,y0,x1,y1 = frame.getbbox()
    parts = []
    if state.startswith(('vent','solarpanel')):
        # Paint the fan grille and photovoltaic cells on the cover. The row of
        # casing visible at its south edge is the lower lip of the enclosure.
        depth = .12 if state.startswith('solarpanel') else .21
        for top,bottom,rise in ((y0,y1-3,depth),(y1-3,y1,depth*.65)):
            for l,t,r,b,patch in opaque_rects(frame.crop((0,top,32,bottom))):
                parts.append(box('Module housing',((l-16)/32,(16-top-b)/32,0),
                                 ((r-16)/32,(16-top-t)/32,rise),
                                 '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XY'))
    else:
        broad = state=='smokestack'
        y = (16-y1)/32
        for l,t,r,b,patch in opaque_rects(frame):
            color = '#%02X%02X%02X' % tuple(np.median(np.asarray(patch)[:,:,:3].reshape(-1,3),axis=0).astype(int))
            # Broaden the base shoe and the stack casting behind the original profile.
            depth = .25 if broad else .16 if b==y1 else .06
            parts.append(box('Mounting foot' if b==y1 else 'Upright',
                ((l-16)/32,y,(y1-b)/32),((r-16)/32,y+depth,(y1-t)/32),color))
        parts.append(box('Original face',((x0-16)/32,y-.002,0),((x1-16)/32,y,(y1-y0)/32),
                         '#FFFFFF',surface=batch.surface(frame.crop((x0,y0,x1,y1))),surfaceAxis='XZ'))
    return parts


def main():
    batch = SurfaceBatch('prefab_fittings','PrefabFittings','CMU3DFittingPaint')
    catalog = json.loads((ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    art, models = Sources(), []
    for p in catalog['prototypes']:
        if 'RMCPrefabGreebleBase' not in p['ancestors']:
            continue
        ref = p['id']
        sprite = p['sprite']
        assert not sprite.get('layers') and sprite['drawdepth']=='Overdoors'
        rsi,state = sprite['sprite'],sprite['state']
        original = art.frame(rsi,state)
        meta = next(s for s in art.metadata[rsi]['states'] if s['name']==state)
        delays = meta.get('delays',[[1]])[0]
        frames = [dict(parts=parts_for(batch,original if i==0 else art.frame(rsi,state,frame=i),state))
                  for i in range(len(delays))]
        models.append(dict(type='cmu3DModel',id='CMU3DFitting'+ref,label=ref,status='draft',
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=rsi,referenceState=state,
            sourceDirections=1,useEntityRotation=True,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
            parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
            description='Original roof accessory artwork and timing. Mount height follows admitted structural geometry. Housing and post depths are inferred.'))
        batch.credit(rsi,art.metadata[rsi])
    assert len(models)==12
    batch.write(models)


if __name__=='__main__':
    main()
