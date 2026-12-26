"""Original Hunter tank casings and inherited storage tank level masks."""
from copy import deepcopy
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box

FILL='Structures/Storage/tanks.rsi'


def main():
    rows=json.loads((GENERATED/'architecture-hunter-appliances.json').read_bytes())['placements']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    art=Sources()
    batch=SurfaceBatch('hunter_tanks','HunterTanks','CMU3DHunterTankArt')
    models=[]
    y,x=np.indices((32,32))
    for ref in sorted({r['prototype'] for r in rows if 'TankFull' in r['prototype']}):
        sprite=sprites[ref]
        base,fill=sprite['layers']
        source=sprite['sprite']
        state=base['state']
        water=state=='watertank'
        kind='Water' if water else 'Fuel'
        last=5 if water else 3
        assert fill['sprite']==FILL and not fill['visible']
        name=fill['state'][:-1]
        offset=sprite.get('offset','0,0')
        dx,dy=[round(float(v)*32)/32 for v in offset.split(',')]
        def patch(image,label,near,far,color='#FFFFFF'):
            return [box(label,((l-16)*.90/32,near,(30-b)/32),((r-16)*.90/32,far,(30-t)/32),
                        color,surface=batch.surface(crop),surfaceAxis='XZ')
                    for l,t,r,b,crop in opaque_rects(image)]
        if not dx:
            masks={}
            for level in range(1,last+1):
                key=name+str(level)
                parts=patch(art.frame(FILL,key),'fill',-.168,-.166)
                masks[key]=dict(delays=[1],frames=[dict(parts=parts)])
            models.append(dict(type='cmu3DModel',id='CMU3DHunterLevel'+kind,label='Hunter cart level windows',
                status='draft',sourcePrototypes=[],referencePrototype=ref,referenceRsi=FILL,referenceState=name+'1',
                sourceDirections=1,sourceSpriteOffset='0,0',spriteStates=masks,
                parts=masks[name+'1']['frames'][0]['parts'],description='Native gauge insert from the inherited solution layer.'))
        pixels=np.array(art.frame(source,state))
        body=[]
        for label,mask,radius in [('handle',y<8,.093),('wheels',y>=25,.146),
                                  ('outer shell',(x<5)|(x>26),.104),('tank',y<32,.166)]:
            region=pixels.copy()
            region[~mask]=0
            pixels[mask]=0
            body+=patch(Image.fromarray(region),label,-radius,radius)
        body+=patch(art.frame(FILL,name+str(last)),'fill',-.168,-.166,'#0064C8' if water else '#660000')
        model=dict(type='cmu3DModel',id='CMU3DHunterTank'+kind+('Offset' if dx else ''),
                   label='Hunter tank cart',status='draft',sourcePrototypes=[ref],referencePrototype=ref,
                   referenceRsi=source,referenceState=state,referenceDirection=0,sourceDirections=1,
                   sourcePinnedFacing=True,sourceSpriteOffset=offset,groundOffset=f'{dx},{dy}',parts=body,
                   spriteStates={state:dict(delays=[1],frames=[dict(parts=body)])},
                   description='Saved full tank with inherited level mask. Width .90 of the source, casing depths and inset level are inferred.')
        models.append(model)
        if not water:
            window=deepcopy(model)
            window.update(id=model['id']+'Window',sourcePrototypes=[],groundOffset='0,.28',
                          description='Inferred .28 northward shift behind the same-cell glass. The tire contact strip rests beyond the floor marking.')
            for part in window['parts']:
                if part['label']=='wheels' and float(part['min'].split(',')[2])==0:
                    for field,edge in (('min',-.02),('max',.02)):
                        a,b,z=map(float,part[field].split(','))
                        part[field]=f'{a},{edge},{z}'
            models.append(window)
        if water and not dx:
            raised=deepcopy(model)
            raised.update(id=model['id']+'RaisedDeck',sourcePrototypes=[])
            for part in raised['parts']:
                for field in ('min','max'):
                    a,b,z=map(float,part[field].split(','))
                    part[field]=f'{a},{b},{z+.054:.7f}'
            models.append(raised)
        batch.credit(source,art.metadata[source])
    batch.credit(FILL,art.metadata[FILL])
    batch.write(models)


if __name__=='__main__':
    main()
