"""Six folded bedrolls on the two lower Hunter racks, including the recycler case."""
import json
import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_shelf_equipment import dimensions, profile
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    rows=json.loads((GENERATED/'architecture-hunter-bedrolls.json').read_bytes())['placements']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    refs={r['prototype'] for r in rows}
    art=Sources()
    batch=SurfaceBatch('hunter_bedrolls','HunterBedrolls','CMU3DHunterBedrollArt')
    models=[]
    for r in catalog['prototypes']:
        if r['id'] not in refs:
            continue
        s=r['sprite']
        layer,=s['layers']
        source=s['sprite']
        state=layer['state']
        assert 'Foldable' in r['components'] and s['overrideDir']=='South' and set(layer)=={'state'}
        image=np.array(art.frame(source,state))
        entry=next(v for v in art.metadata[source]['states'] if v['name']==state)
        assert 'delays' not in entry
        label,edge,inside=dimensions('rollerbed.rsi',state)
        height=profile(image,edge,inside)
        parts=[]
        for z in np.unique(height[image[:,:,3]>0]):
            region=image.copy()
            region[height!=z]=0
            for l,t,right,b,crop in opaque_rects(Image.fromarray(region)):
                parts.append(box(label,((l-16)*.68/32,(16-b)/32,0),((right-16)*.68/32,(16-t)/32,z),
                                 '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
        offset=s['offset']
        pivot=','.join(str(round(float(n)*32)/32) for n in offset.split(','))
        models.append(dict(type='cmu3DModel',id='CMU3DHunterShelf'+r['id'],label='Hunter folded bedding',status='draft',
                           sourcePrototypes=[r['id']],referencePrototype=r['id'],referenceRsi=source,referenceState=state,
                           referenceDirection=0,sourceDirections=entry.get('directions',1),
                           groundOffset=pivot,parts=parts,folded=True,
                           alternateFoldModel='CMU3DMapFieldBed'+r['id'].removeprefix('CMUHunterShipPlaced')+'Open',
                           placement='surface',
                           description='Folded rack display. Original wrapper artwork and pixel offset with width inferred at .68 scale to fit between posts and 2 to 4.5 pixel thickness. The deployed pose uses the field bed model.'))
        batch.credit(source,art.metadata[source])
    assert len(models)==6
    batch.write(models)


if __name__=='__main__':
    main()
