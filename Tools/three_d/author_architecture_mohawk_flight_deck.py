"""Mohawk cockpit panel bank with per-save registration and stock frames."""
from collections import defaultdict
import json

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def panel(image,batch):
    left,top,right,bottom=image.getbbox()
    center=(left+right)/2
    parts=[box('plinth',(-.29,-.12,0),(.29,.18,.1),'#323236'),
           box('housing',(-.25,-.08,.1),(.25,.18,.41),'#41434A')]
    for y,end,near in ((top,top+6,-.105),(top+6,bottom-9,-.134),(bottom-9,bottom,-.18)):
        for x in (left,left+24):
            for l,t,r,b,patch in opaque_rects(image.crop((x,y,min(x+24,right),end))):
                parts.append(box('instrument fascia',
                                 ((x+l-center)/38,near,.41+(bottom-y-b)/39),
                                 ((x+r-center)/38,.18,.41+(bottom-y-t)/39),
                                 '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
    assert len(parts)<=128
    return parts


def main():
    rows=json.loads((GENERATED/'architecture-mohawk-assemblies.json').read_bytes())['placements']
    cat=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in cat['prototypes']}
    grouped=defaultdict(set)
    for r in rows:
        s=sprites[r['prototype']]
        if not r['sprite'].endswith('controls.rsi'):
            continue
        layer,=s['layers']
        assert not s.get('noRot') and r['world'][2]==0
        grouped[s['sprite'],layer['state'],s['offset']].add(r['prototype'])
    assert len(grouped)==10
    batch=SurfaceBatch('mohawk_flight_deck','MohawkFlightDeck','CMU3DMohawkFlightDeckArt')
    art=Sources()
    models=[]
    for (src,state,offset),refs in sorted(grouped.items()):
        art.frame(src,state)
        meta=next(v for v in art.metadata[src]['states'] if v['name']==state)
        delays=meta['delays'][0]
        assert len(delays)==3 and meta.get('directions',1)==1
        frames=[dict(parts=panel(art.frame(src,state,0,i),batch)) for i in range(len(delays))]
        kind=src.split('/')[-2].title().replace('_','')
        suffix='CenterLow' if offset=='-0.03125,0.0625' else 'Center' if state=='console' else 'Right' if state=='system_monitor' else 'Left'
        name='CMU3DMohawkFlightDeck'+kind+suffix
        models.append(dict(type='cmu3DModel',id=name,label=kind+' flight deck '+suffix,status='draft',
              sourcePrototypes=sorted(refs),referencePrototype=min(refs),referenceRsi=src,
              referenceState=state,referenceDirection=0,sourceDirections=1,sourceSpriteRotates=True,
              sourceSpriteOffset=offset,groundOffset='0,0.32',rotateGroundOffset=True,useEntityRotation=True,
              parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
              description='Inferred stepped panel and support. Registered against the inside nose at y=10, behind the saved seats. Painted width at 38 pixels per tile and height at 39 keep all three stations separate.'))
        batch.credit(src,art.metadata[src])
    batch.write(models)


if __name__=='__main__':
    main()
