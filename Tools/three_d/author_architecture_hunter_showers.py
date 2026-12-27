"""Wall fittings inside the Hunter shower room, including both corner pairs."""
import json
import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    rows=json.loads((GENERATED/'architecture-hunter-washroom.json').read_bytes())['placements']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={r['id']:r.get('sprite') for r in catalog['prototypes']}
    refs={r['prototype'] for r in rows if 'Shower' in r['prototype']}
    art=Sources()
    batch=SurfaceBatch('hunter_showers','HunterShowers','CMU3DHunterShowerArt')
    models=[]
    for ref in sorted(refs):
        s=sprites[ref]
        layer,=s['layers']
        side=s['overrideDir']
        direction=('South','North','East').index(side)
        source=s['sprite']
        assert layer['state']=='shower'
        pixels=np.array(art.frame(source,'shower',direction))
        entry=next(v for v in art.metadata[source]['states'] if v['name']=='shower')
        assert entry['directions']==4 and 'delays' not in entry
        tint=layer['color']
        parts=[]
        y,x=np.indices((32,32))
        if side=='North':
            # The short north-facing sprite shows the arm from above. Match the
            # exposed riser's elevations to its two fully visible neighbors.
            parts.append(box('lower collar',(-.075,-.522,1.28),(.044,-.408,1.48),'#534739'))
            parts.append(box('riser',(-.054,-.519,1.48),(.023,-.442,2.17),'#75634E'))
        for name,mask in [('head',y< (28 if side=='North' else 6)),('collar',y>=16),('pipe',y<32)]:
            region=pixels.copy()
            region[~mask]=0
            pixels[mask]=0
            for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
                if side=='North':
                    lo=((l-16)/32,-.522+(32-b)/32,2.17)
                    hi=((r-16)/32,-.522+(32-t)/32,2.27 if name=='head' else 2.25)
                elif side=='East':
                    width={'head':.095,'collar':.076,'pipe':.043}[name]
                    lo=(-.522+l/32,-width,2.28-b*.05)
                    hi=(-.522+r/32,width,2.28-t*.05)
                else:
                    near,far={'head':(.22,.38),'collar':(.39,.522),'pipe':(.407,.502)}[name]
                    lo=((l-16)/32,near,2.28-b*.05)
                    hi=((r-16)/32,far,2.28-t*.05)
                parts.append(box(name,lo,hi,tint,surface=batch.surface(crop),surfaceAxis='XY' if side=='North' else 'XZ'))
        if side=='South':
            parts.append(box('elbow',(-.052,.38,2.01),(.021,.502,2.09),'#655643'))
        poses={'shower':dict(frames=[dict(parts=parts)],delays=[1])}
        models.append(dict(type='cmu3DModel',id='CMU3DHunterShower'+side,status='draft',label='Hunter shower '+side,
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=source,referenceState='shower',
            referenceDirection=direction,sourceDirections=4,sourcePinnedFacing=True,referenceTint=tint,
            sourceSpriteOffset=s.get('offset','0,0'),parts=parts,spriteStates=poses,
            description='Stock shower facing mounted to the recessed wall at .522. Height 1.28 to 2.28, hidden riser, elbow and thickness are inferred.'))
        batch.credit(source,art.metadata[source])
    assert len(models)==3
    batch.write(models)


if __name__=='__main__':
    main()
