"""Account for the master's stage 58 hull findings against the architecture queue."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED,HULL
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids


def main(audit):
    sources={}
    def paired(file):
        raw=(audit/file).read_bytes()
        sources[file]=sha256(raw).hexdigest()
        rows=json.loads(raw)
        by_mode=[{r['uid']:{k:v for k,v in r.items() if k!='whole'} for r in rows if r['whole']==mode} for mode in (False,True)]
        assert len(rows)==2*len(by_mode[0]) and by_mode[0]==by_mode[1]
        return by_mode[0].values()
    findings={}
    ship_dir='Content.CMU/Resources/Maps/CMU14/Ships/HunterShip/'
    for deck in ('huntership','huntership_lower','huntership_upper'):
        path=ship_dir+deck+'.yml'
        exact=[('shelf contents',f'stage58-shelf-wall-exact-{deck}.json')]
        if deck!='huntership_lower':
            exact.append(('mortuary case or display',f'stage58-new-hunter-wall-exact-{deck}.json'))
        for family,file in exact:
            for row in paired(file):
                if row['intersections']:
                    findings[path,row['uid']]=dict(path=path,uid=row['uid'],family=family,hulls=row['intersections'])
    for deck,file in [('huntership_lower','stage58-coffin-wall-stock-order.json'),('huntership','stage58-new-hunter-wall-order.json')]:
        for row in paired(file):
            if row['wallUnexpected'] or row['coffinUnexpected']:
                path=ship_dir+deck+'.yml'
                finding=findings.setdefault((path,row['uid']),dict(path=path,uid=row['uid'],family='ancient coffin'))
                finding['order']=dict(hull=row['peer'],unexpectedWallPixels=row['wallUnexpected'],
                                      unexpectedPropPixels=row['coffinUnexpected'])
    coffin_path=ship_dir+'huntership_lower.yml'
    coffins={r['uid'] for r in json.loads((GENERATED/'architecture-hunter-ancient-coffins-review.json').read_bytes())['placements']}
    exact=[]
    for whole in (False,True):
        file=audit/'stage58-hunter-neighborhoods'/f'huntership_lower-{whole}.glb'
        raw=file.read_bytes()
        sources[file.relative_to(audit).as_posix()]=sha256(raw).hexdigest()
        nodes,_=placed_meshes(file)
        walls={k:v for k,v in nodes.items() if v['extras']['sourcePrototype'].startswith(HULL)}
        hits={}
        cache={}
        def boxes(uid):
            if uid not in cache:
                assert np.allclose(nodes[uid]['rotation'],[0,0,0,1])
                cache[uid]=exported_solids(raw,{uid:nodes[uid]})[uid]
            return cache[uid]
        for uid in sorted(coffins):
            case=boxes(uid)
            for w,node in walls.items():
                center=np.array(node['translation'])[[0,2]]
                # The connected hull model is one grid cell wide.
                if np.any(center+.5 < case[:,0,[0,2]].min(axis=0)) or np.any(center-.5 > case[:,1,[0,2]].max(axis=0)):
                    continue
                wall=boxes(w)
                spans=np.minimum(case[:,None,1],wall[None,:,1])-np.maximum(case[:,None,0],wall[None,:,0])
                overlap=spans[(spans>1e-6).all(axis=2)]
                if len(overlap):
                    hits.setdefault(uid,[]).append(dict(uid=w,boxPairs=len(overlap),maxVertical=round(float(overlap[:,1].max()),6)))
        exact.append(hits)
    assert exact[0]==exact[1]
    for uid,hulls in exact[0].items():
        finding=findings.setdefault((coffin_path,uid),dict(path=coffin_path,uid=uid,family='ancient coffin'))
        finding['hulls']=hulls
    neighborhood_file=GENERATED/'hunter-rack-and-shelf-neighborhood-review.json'
    raw=neighborhood_file.read_bytes()
    sources[neighborhood_file.name]=sha256(raw).hexdigest()
    for path,deck in json.loads(raw)['maps'].items():
        for pair in deck['solidOverlaps']:
            if pair['otherPrototype'].startswith(HULL):
                continue
            uid=pair['uid']
            finding=findings.setdefault((path,uid),dict(path=path,uid=uid,family='shelf contents'))
            finding.setdefault('furnishedSceneContacts',[]).append(pair)
    rows=sorted(findings.values(),key=lambda r:(r['path'],r['uid']))
    report=dict(stage=58,sources=sources,counts=dict(Counter(r['family'] for r in rows)),placements=rows,
                note='Hull checks use the two stage 58 neighborhood exports. Other furnished-scene contacts come from the published master rack and shelf replay. Solid intersections and wrong stock pixel order are recorded separately.')
    (GENERATED/'architecture-hunter-master-hull-findings.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report['counts'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('audit',type=Path)
    main(parser.parse_args().audit)
