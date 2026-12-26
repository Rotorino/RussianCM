"""Sample each overlapping border from both exported display housings."""
import argparse
import json
from pathlib import Path

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from planet_placed_glb_check import placed_meshes


def main(meshes):
    seams=json.loads((GENERATED/'architecture-hunter-screen-mounts.json').read_bytes())['seams']
    faces=json.loads((GENERATED/'architecture-hunter-south-screen-faces.json').read_bytes())['placements']
    stock_order=json.loads((GENERATED/'architecture-hunter-screen-seam-order.json').read_bytes())['placements']
    winners={(r['map'],frozenset(r['uids'])):r['frontUid'] for r in stock_order}
    evidence=[]
    for path in sorted({s['path'] for s in seams}):
        for mode in ('region','whole'):
            nodes,trace=placed_meshes(meshes/(Path(path).stem+'-'+mode+'.glb'))
            for seam in (s for s in seams if s['path']==path):
                left,right=seam['uids']
                lcol,rcol=seam['localColumns'][0]
                lrow,rrow=np.array(seam['localRows']).T
                assert len(lrow)==seam['pixelCount']
                faces_at_depth=[]
                samples=[]
                for uid,col,rows in [(left,lcol,lrow),(right,rcol,rrow)]:
                    root=nodes[uid]
                    x,z,depth=root['translation']
                    center=next(r['centerElevation'] for r in faces if r['uid']==uid and r['path']==path and r['mode']==mode)
                    xy=np.c_[np.full(len(rows),(col-15.5)/32),center+(15.5-rows)/32]
                    samples.append(xy+[x,z])
                    front,paint=trace(root,xy,front=True,highest=True)
                    back,_=trace(root,xy,front=True,lowest=True)
                    assert np.all(paint==seam['matchingColors'][0]) and np.all(front>back)
                    faces_at_depth.append((front+depth,back+depth))
                assert np.allclose(*samples,atol=.0001,rtol=0)
                winner=winners[Path(path).stem,frozenset((left,right))]
                front,behind=faces_at_depth if winner==left else faces_at_depth[::-1]
                assert np.all(front[0]>behind[0])
                error=float(np.max(np.abs(front[1]-behind[0])))
                assert error<1e-6,(path,left,right,mode,error)
                evidence.append(dict(path=path,mode=mode,uids=[left,right],frontUid=winner,contactPixels=len(lrow),
                                     maxContactErrorTiles=round(error,9)))
    assert sum(s['contactPixels'] for s in evidence)==360
    (meshes/'seams.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print('All 15 seams close at all 180 shared pixels in both exports.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',type=Path)
    main(parser.parse_args().meshes)
