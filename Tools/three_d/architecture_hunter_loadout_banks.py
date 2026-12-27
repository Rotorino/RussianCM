"""Locate adjacent loadout vendor sections, backing and painted seams on the saved Hunter maps."""
from collections import defaultdict
import json
from math import floor

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources


SOURCE='CMU14/HunterShip/obj/items/hunter/pred_vendor.rsi'


def main():
    queue=json.loads((GENERATED/'architecture-ship-assembly-queue.json').read_bytes())
    catalog={r['id']:r for r in json.loads((GENERATED/'all-maps/inventory.json').read_bytes())['prototypes']}
    maps=defaultdict(dict)
    for group in queue['placements'].values():
        for path,uid,ref in group:
            if (catalog[ref].get('sprite') or {}).get('sprite')==SOURCE:
                maps[path][uid]=ref
    art=Sources()
    banks=[]
    for path,targets in maps.items():
        _,records=scene.read_map(bm.ROOT/path)
        cells=defaultdict(list)
        rows=defaultdict(list)
        for uid,rec in records.items():
            t=rec['components'].get('Transform',{})
            if 'parent' not in t:
                continue
            x,y=scene.finite_vector(t.get('pos','0,0'))
            cells[t['parent'],floor(x),floor(y)].append(dict(uid=uid,prototype=rec['prototype']))
            if uid in targets:
                assert targets[uid]==rec['prototype']
                rows[t['parent'],y].append((x,uid))
        for (parent,y),row in rows.items():
            sections=[]
            right=None
            for x,uid in sorted(row):
                ref=targets[uid]
                sprite={**catalog[ref]['sprite'],**records[uid]['components'].get('Sprite',{})}
                layers=sprite['layers']
                states={layer['state'] for layer in layers}
                assert len(states)==1 and scene.finite_vector(sprite['offset'])==(0,.5)
                state=next(iter(states))
                first=art.frame(SOURCE,state)
                assert first.size==(32,64)
                meta=next(s for s in art.metadata[SOURCE]['states'] if s['name']==state)
                delays=meta.get('delays',[[1]])[0]
                frames=np.array([np.asarray(art.frame(SOURCE,state,frame=i)) for i in range(len(delays))])
                opaque=frames[:,:,:,3]>0
                if not sections or x!=sections[-1]['position'][0]+1:
                    sections=[]
                    banks.append(dict(path=path,grid=parent,sections=sections))
                    right=None
                section=dict(uid=uid,prototype=ref,position=[x,y],spriteOffset=[0,.5],state=state,
                             delays=delays,layers=layers,alphaValues=np.unique(frames[:,:,:,3]).tolist(),
                             frameFootprintStable=bool((opaque==opaque[0]).all()),
                             pivotCell=[peer for peer in cells[parent,floor(x),floor(y)] if peer['uid']!=uid],
                             rearCell=cells[parent,floor(x),floor(y)+1])
                assert 'YautjaGearRack' in catalog[ref]['components']
                if right is not None:
                    contacts=np.count_nonzero(right[:,None,:]&opaque[None,:,:,0],axis=2)
                    section['leftSeam']=dict(neighbor=sections[-1]['uid'],minRows=int(contacts.min()),
                                              maxRows=int(contacts.max()),framePairs=int(contacts.size))
                sections.append(section)
                right=opaque[:,:,-1]
    assert sum(len(bank['sections']) for bank in banks)==sum(map(len,maps.values()))==18
    for bank in banks:
        sections=bank['sections']
        length=len(sections)
        merged=SOURCE.replace('pred_vendor.rsi',f'pred_vendor_merged_{length}.rsi')
        first=art.frame(merged,'pred_vendor_merged')
        assert first.size==(32*length,64)
        delays=next(s for s in art.metadata[merged]['states'] if s['name']=='pred_vendor_merged')['delays'][0]
        differences=[]
        for i in range(len(delays)):
            combined=np.asarray(art.frame(merged,'pred_vendor_merged',frame=i))
            pieces=np.concatenate([np.asarray(art.frame(SOURCE,s['state'],frame=i%len(s['delays']))) for s in sections],axis=1)
            visible=(combined[:,:,3]>0)|(pieces[:,:,3]>0)
            differences.append(int((visible&np.any(combined!=pieces,axis=2)).sum()))
        bank['clientMerge']=dict(primary=sections[0]['uid'],hidden=[s['uid'] for s in sections[1:]],
                                 rsi=merged,state='pred_vendor_merged',spriteOffset=[(length-1)/2,.5],
                                 delays=delays,visiblePixelsDifferentFromSourceSections=differences)
    for path in maps:
        _,records=scene.read_map(bm.ROOT/path)
        for bank in (b for b in banks if b['path']==path):
            left,y=bank['sections'][0]['position']
            right=bank['sections'][-1]['position'][0]
            nearby=[]
            for uid,record in records.items():
                t=record['components'].get('Transform',{})
                if uid in maps[path] or t.get('parent')!=bank['grid']:
                    continue
                x,cy=scene.finite_vector(t.get('pos','0,0'))
                if left-1<=x<=right+1 and y-1<=cy<=y+1:
                    nearby.append(dict(uid=uid,prototype=record['prototype'],position=[x,cy]))
            bank['neighbors']=nearby
    report=dict(banks=banks,source=SOURCE,note='Saved seams describe the individual sections. With the full row present, YautjaGearRackClientSystem selects the merged RSI on the leftmost entity, hides its unshaded layer and hides the other entities. Merge entries follow this client rule. The loadout bank review records the connected stock owner checks, exported meshes and deck contacts for these rows.')
    (GENERATED/'architecture-hunter-loadout-banks.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(banks),'banks;',sum(len(bank['sections'])-1 for bank in banks),'adjacent seams')


if __name__=='__main__':
    main()
