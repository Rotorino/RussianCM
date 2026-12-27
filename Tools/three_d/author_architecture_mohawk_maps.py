"""Animated Mohawk chart tables with per-save registration and stock frames."""
from collections import defaultdict
import json

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def table(image,batch):
    assert image.getbbox()==(11,20,53,85)
    parts=[]
    for side in (-1,1):
        for end in (-1,1):
            x,y=side*.36,end*.60
            parts.append(box('corner support',(x-.065,y-.065,0),(x+.065,y+.065,.75),'#313139'))
        x=side*.36
        parts.append(box('runner',(x-.055,-.65,.16),(x+.055,.65,.245),'#48474B'))
    parts.append(box('instrument tray',(-.414,-.66,.615),(.414,.66,.75),'#25252B'))
    for left,right in ((11,21),(21,43),(43,53)):
        height=.842 if left==21 else .87
        for y in (20,52,84):
            for l,t,r,b,patch in opaque_rects(image.crop((left,y,right,min(85,y+32)))):
                parts.append(box('map' if left==21 else 'raised rail',
                                 ((left+l-32)/43,(52.5-y-b)/42,.75),
                                 ((left+r-32)/43,(52.5-y-t)/42,height),
                                 '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XY'))
    assert len(parts)<=128,len(parts)
    return parts


def main():
    rows=json.loads((GENERATED/'architecture-mohawk-assemblies.json').read_bytes())['placements']
    cat=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in cat['prototypes']}
    grouped=defaultdict(set)
    for r in rows:
        s=sprites[r['prototype']]
        if not r['sprite'].endswith('modules.rsi') or s['layers'][0]['state']!='omaha_map':
            continue
        assert s['state']=='maptable' and not s.get('noRot') and r['world'][2]==0
        grouped[s['sprite'],s['offset']].add(r['prototype'])
    assert len(grouped)==4
    batch=SurfaceBatch('mohawk_maps','MohawkMaps','CMU3DMohawkMapArt')
    art=Sources()
    models=[]
    state='omaha_map'
    for (src,offset),refs in sorted(grouped.items()):
        art.frame(src,state)
        meta=next(v for v in art.metadata[src]['states'] if v['name']==state)
        delays=meta['delays'][0]
        assert len(delays)==48 and meta.get('directions',1)==1
        frames=[dict(parts=table(art.frame(src,state,0,i),batch)) for i in range(len(delays))]
        kind='Midway' if offset=='0,0.625' else 'Omaha'
        name='CMU3DMohawkChartTable'+kind+('Navy' if 'navy' in src else '')
        models.append(dict(type='cmu3DModel',id=name,label=kind+' chart table',status='draft',
              sourcePrototypes=sorted(refs),referencePrototype=min(refs),referenceRsi=src,
              referenceState=state,referenceDirection=0,sourceDirections=1,sourceSpriteRotates=True,
              sourceSpriteOffset=offset,groundOffset='0,0.5',rotateGroundOffset=True,useEntityRotation=True,
              parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
              description='Map table. Half-tile north registration centers the stock table across two cells. Footprint at 43 by 42 pixels per tile clears Midway seat 921. Height, rails, runners, supports and .842 display height inferred from artwork and cabin bay.'))
        batch.credit(src,art.metadata[src])
    batch.write(models)


if __name__=='__main__':
    main()
