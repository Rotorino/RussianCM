"""Attribute master replay intersections to the fitted case and surrounding hull solids."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np

from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids


def main(audit,out):
    master=json.loads((audit/'stage58-mortuary-wall-cycle.json').read_bytes())
    results=[]
    for mode in ('region','whole'):
        hull_file=audit/'stage58-target-neighborhoods'/f'huntership-{mode=="whole"}.glb'
        hulls,_=placed_meshes(hull_file)
        for pose in ('saved','open','reclosed'):
            case_file=audit/'stage58-independent-case-cycle'/f'{pose}-{mode}.glb'
            cases,_=placed_meshes(case_file)
            subset=[r for r in master if r['pose']==pose and r['mode']==mode]
            raw=case_file.read_bytes()
            case_boxes=exported_solids(raw,{r['uid']:cases[r['uid']] for r in subset})
            hull_bytes=hull_file.read_bytes()
            wall_boxes={w:exported_solids(hull_bytes,{w:hulls[w]})[w] for w in {r['wall'] for r in subset}}
            for r in subset:
                u,w=r['uid'],r['wall']
                a,b=case_boxes[u],wall_boxes[w]
                lo=np.maximum(a[:,None,0],b[None,:,0])
                hi=np.minimum(a[:,None,1],b[None,:,1])
                i,j=np.where(((hi-lo)>1e-6).all(axis=2))
                layers={}
                if mode=='region':
                    def names(binary, node):
                        length=int.from_bytes(binary[12:16],'little')
                        nodes=json.loads(binary[20:20+length])['nodes']
                        return [nodes[c]['name'] for c in node['children']]
                    case_names=names(raw,cases[u])
                    wall_names=names(hull_bytes,hulls[w])
                    assert len(case_names)==len(a) and len(wall_names)==len(b)
                    layers=dict(Counter(case_names[m]+' / '+wall_names[n] for m,n in zip(i,j)))
                delta=np.asarray(cases[u]['translation'])-hulls[w]['translation']
                # Distance along the room normal required to clear all intersecting boxes.
                sign=np.sign(delta[2])
                push=(b[j,1,2]-a[i,0,2]) if sign>0 else (a[i,1,2]-b[j,0,2])
                results.append(dict(uid=u,wall=w,mode=mode,pose=pose,intersectingPairs=len(i),parts=layers,
                                    maxRoomwardShift=round(float(np.max(push,initial=0)),6),
                                    wallDrawDepth=r['wallDepth'],caseDrawDepth=r['depth'],
                                    intendedHullPixels=r['expectedWall'],visibleHullPixels=r['actualWall'],
                                    wrongHullPixels=r['wallAhead'],standalonePaintDifferences=r['difference']))
    def comparable(mode):
        return [{k:v for k,v in r.items() if k not in ('mode','parts')} for r in results if r['mode']==mode]
    assert comparable('region')==comparable('whole')
    assert len(results)==48
    out.write_text(json.dumps(dict(placements=results,notes=[
        'Shift is a diagnostic lower bound for clearing the intersecting solids along the hull normal. It does not authorize moving the saved pivots or model.',
        'Solo case paint matches in the master replay. The wall-in-front pixels measure the assembled projection.']),indent=2)+'\n')
    print([(r['uid'],r['pose'],r['intersectingPairs'],r['maxRoomwardShift']) for r in results if r['mode']=='region' and r['uid'] in (203727,203731)])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('audit',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    main(args.audit,args.out)
