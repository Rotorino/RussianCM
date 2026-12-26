"""Measure solid height above the intersecting shelf items in the master's deck meshes."""
import argparse
import json
from pathlib import Path

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids


def main(meshes):
    ledger=json.loads((GENERATED/'architecture-hunter-master-hull-findings.json').read_bytes())
    targets=[r for r in ledger['placements'] if r['family']=='shelf contents' and r.get('hulls')]
    results=[]
    for path in sorted({r['path'] for r in targets}):
        for whole in (False,True):
            file=meshes/f'{Path(path).stem}-{whole}.glb'
            nodes,trace=placed_meshes(file)
            raw=file.read_bytes()
            for row in (r for r in targets if r['path']==path):
                uid=row['uid']
                node=nodes[uid]
                solids=exported_solids(raw,{uid:node})[uid]
                lo,hi=solids[:,0].min(axis=0),solids[:,1].max(axis=0)
                # Shelf items use a source-pixel-aligned grid in the horizontal plane.
                x,z=np.meshgrid(np.arange(lo[0]+1/64,hi[0],1/32),np.arange(lo[2]+1/64,hi[2],1/32))
                xy=np.c_[x.ravel(),z.ravel()]
                def tops(n):
                    pos=np.asarray(n['translation'])
                    top,_=trace(n,xy-pos[[0,2]],highest=True)
                    return top+pos[1]
                item=tops(node)
                for hull in row['hulls']:
                    host=hull['uid']
                    wall=tops(nodes[host])
                    mask=np.isfinite(item)&np.isfinite(wall)&(wall>item+1e-5)
                    assert mask.any(),(uid,host)
                    diff=wall[mask]-item[mask]
                    results.append(dict(path=path,uid=uid,hull=host,whole=whole,
                                        coveredPixels=int(mask.sum()),minimumRise=round(float(diff.min()),6),
                                        maximumRise=round(float(diff.max()),6)))
    assert [r|{'whole':True} for r in results if not r['whole']]==[r for r in results if r['whole']]
    assert len(results)==106
    (GENERATED/'architecture-hunter-shelf-wall-clearance.json').write_text(json.dumps(dict(placements=results,
        note='Vertical separation from the item top to the wall top at opaque shelf pixels hidden by the hull. Moving a whole item up by the maximum would clear this hull in the top view; the existing rack attachment would also have to be maintained.'),indent=2)+'\n')
    print(len(results)//2,'wall contacts;',sum(r['coveredPixels'] for r in results if not r['whole']),'pixel samples;',
          min(r['minimumRise'] for r in results),max(r['maximumRise'] for r in results),'tiles')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',type=Path)
    main(parser.parse_args().meshes)
