"""Hunter kitchen fixtures and the separate portions saved around their feet."""
from copy import deepcopy
import json
import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_shelf_equipment import profile
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def rack(image,batch):
    parts=[]
    pixels=np.array(image)
    y,x=np.indices((32,32))
    for name,mask,depth in [('feet',y>=28,.048),('cross rail',y<=3,.042),
                            ('uprights',(x<10)|(x>=21),.035),('hangers',y<32,.018)]:
        region=pixels.copy()
        region[~mask]=0
        pixels[mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
            parts.append(box(name,((l-16)/32,.14-depth,(31-b)*.067),
                             ((r-16)/32,.14+depth,(31-t)*.067),'#FFFFFF',
                             surface=batch.surface(crop),surfaceAxis='XZ'))
    # Diagonal source pixels only meet at corners. Connect their rear faces
    # along the turned feet so each upright has a continuous load path.
    for left,right in ((5,8),(23,26)):
        parts.append(box('foot web',((left-16)/32,.15,.045),((right-16)/32,.17,.16),'#54463C'))
    return parts


def portion(image,batch):
    pixels=np.array(image)
    height=profile(pixels,.6,1.8)
    parts=[]
    for z in np.unique(height[pixels[:,:,3]>0]):
        region=pixels.copy()
        region[height!=z]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
            parts.append(box('portion',((l-16)/80,(16-b)/80,0),((r-16)/80,(16-t)/80,float(z)),
                             '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
    return parts


def main():
    rows=json.loads((GENERATED/'architecture-hunter-spikes.json').read_bytes())['placements']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    fixtures={r['prototype'] for r in rows}
    contents=[n['prototype'] for r in rows for n in r['neighbors'] if n['delta']==[0,0] and
              n['prototype'].startswith('CMUHunterShipPlacedFoodMeat')]
    assert len(fixtures)==1 and len(contents)==15 and len(set(contents))==13
    batch=SurfaceBatch('hunter_kitchen','HunterKitchen','CMU3DHunterKitchenArt')
    models=[]
    art=Sources()
    for ref in sorted(fixtures|set(contents)):
        s=sprites[ref]
        layer,=s['layers']
        assert s['overrideDir']=='South' and not layer.get('color')
        state=layer['state']
        source=s['sprite']
        image=art.frame(source,state)
        entry=next(v for v in art.metadata[source]['states'] if v['name']==state)
        assert 'delays' not in entry and entry.get('directions',1)==1
        offset=s.get('offset','0,0')
        pivot=','.join(str(round(float(v)*32)/32) for v in offset.split(','))
        parts=(rack if ref in fixtures else portion)(image,batch)
        suffix='Rack' if ref in fixtures else state.title()+ref.split('Offset')[-1]
        model=dict(type='cmu3DModel',id='CMU3DHunterKitchen'+suffix,status='draft',
                   label='Hunter kitchen '+state,sourcePrototypes=[ref],referencePrototype=ref,
                   referenceRsi=source,referenceState=state,referenceDirection=0,sourceDirections=1,
                   sourcePinnedFacing=True,sourceSpriteOffset=offset,groundOffset=pivot,parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Stock kitchen display. Height 2.01 and rearward .14 rack depth registration inferred. Separate portions use the saved offsets and inferred .20 width at floor level.')
        raised=deepcopy(model)
        raised.update(id=model['id']+'RaisedDeck',sourcePrototypes=[])
        for part in raised['parts']:
            for key in ('min','max'):
                x,y,z=map(float,part[key].split(','))
                part[key]=f'{x}, {y}, {z+.05:.6f}'
        models.extend([model,raised])
        batch.credit(source,art.metadata[source])
    batch.write(models)


if __name__=='__main__':
    main()
