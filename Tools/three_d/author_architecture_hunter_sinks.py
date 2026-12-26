"""Animated Hunter wall basins with separately painted rims, lining and front skirt."""
import json
import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def basin(image,east,tint,batch):
    pixels=np.array(image)
    y,x=np.indices((32,32))
    base=24 if east else 25
    well=((x>=13)&(x<22)&(y>=10)&(y<23)) if east else ((x>=7)&(x<24)&(y>=14)&(y<23))
    faucet=((x>=20)&(x<23)&(y>=15)&(y<18)) if east else ((x>=13)&(x<17)&(y<14))
    parts=[]
    for name,mask,top in [('apron',y>=base,1.14),('tap',faucet,1.25),('lining',well,1.065),('rim',y<32,1.14)]:
        region=pixels.copy()
        region[~mask]=0
        pixels[mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
            left,right=((.522-(24-q)/32 if east else (q-16)/32) for q in (l,r))
            if name=='apron':
                near=.1875-8/32 if east else .522-15/32
                lo=(left,near-.015,1.14-(b-base)*.035)
                hi=(right,near,1.14-(t-base)*.035)
            else:
                near,far=((.1875+(16-q)/32 if east else .522-(q-10)/32) for q in (b,t))
                lo=(left,near,1.)
                hi=(right,far,top)
            parts.append(box(name,lo,hi,tint,surface=batch.surface(crop),surfaceAxis='XZ' if name=='apron' else 'XY'))
    if not east:
        for x in (-.19,.13):
            parts.append(box('rear bracket',(x,.4595,1.01),(x+.06,.522,1.11),'#584C40'))
    return parts


def main():
    rows=json.loads((GENERATED/'architecture-hunter-washroom.json').read_bytes())['placements']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={r['id']:r.get('sprite') for r in catalog['prototypes']}
    refs={r['prototype'] for r in rows if 'Sink' in r['prototype']}
    art=Sources()
    batch=SurfaceBatch('hunter_sinks','HunterSinks','CMU3DHunterSinkArt')
    models=[]
    for ref in sorted(refs):
        s=sprites[ref]
        layer,fill=s['layers']
        side=s['overrideDir']
        direction=('South','North','East').index(side)
        source=s['sprite']
        state=layer['state']
        assert state=='sink_emptied_animation' and not fill['visible']
        tint=layer['color']
        art.frame(source,state,direction)
        entry=next(v for v in art.metadata[source]['states'] if v['name']==state)
        delays=entry['delays'][direction]
        frames=[dict(parts=basin(art.frame(source,state,direction,i),direction==2,tint,batch)) for i in range(len(delays))]
        models.append(dict(type='cmu3DModel',id='CMU3DHunterSink'+side,status='draft',label='Hunter basin '+side,
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=source,referenceState=state,
            referenceDirection=direction,sourceDirections=4,sourcePinnedFacing=True,referenceTint=tint,
            sourceSpriteOffset=s['offset'],parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
            description='Saved empty sink. Inferred 1.14 rim height and .14 skirt clear adjacent tables. Depth ends at recessed wall. Filled appearance uses native fallback.'))
        batch.credit(source,art.metadata[source])
    assert len(models)==2
    batch.write(models)


if __name__=='__main__':
    main()
