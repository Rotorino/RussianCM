"""Measure counter stops, unchanged delivery center, neighbors, and rest of shutter run."""
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np
from architecture_hunter_gallery_inventory import GENERATED
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def gap(a,b):
    spans=np.minimum(a[:,None,1],b[None,:,1])-np.maximum(a[:,None,0],b[None,:,0])
    return round(float(-spans.min(axis=2).max()),6)


def main():
    root=Path(os.environ['TEMP'])/'cmu-architecture-ship-dispense'
    checks=[]
    for opened,out in [(False,root),(True,root/'open')]:
        for mode in ('region','whole'):
            path=out/f'USSBushMultiZ0-{mode}.glb'
            nodes,_=placed_meshes(path)
            shapes=bounds(path.read_bytes())
            for u,y,door,left,right,neighbor,window in [(16,24.5,15,951,923,4269,859),(1152,22.5,5815,852,786,5813,3062)]:
                assert nodes[u]['translation']==[22.5,0,-y]
                table=shapes[u]
                shutter=shapes[door]
                assert nodes[door]['extras']['modelId']=='CMU3DHybrisaHeavyShutter'+('Open' if opened else '')
                assert np.isclose(table[:,0,1].min(),0)
                assert np.isclose(shutter[:,0,1].min(),.87 if opened else .86) and np.isclose(shutter[:,1,1].max(),2.74)
                assert np.isclose(shapes[neighbor][:,0,1].min(),0)
                def centered(b):
                    return b[(b[:,0,0]<22.5)&(b[:,1,0]>22.5)&(b[:,0,2]<-y)&(b[:,1,2]>-y)]
                assert np.isclose(centered(table)[:,1,1].max(),.86)
                bar=round(float(centered(shutter)[:,0,1].min()),6)
                assert bar>2 if opened else bar==.86
                gaps={k:gap(table,b) for k,b in shapes.items() if k!=u}
                assert min(gaps.values())>=-1e-6 and gaps[left]==gaps[right]==.01 and gaps[door]==0
                assert min(gap(shutter,b) for k,b in shapes.items() if k!=door)>=-1e-6
                checks.append(dict(uid=u,mode=mode,open=opened,shutter=door,centerBar=bar,gaps=gaps,
                    adjacentShutterWindow=[neighbor,window,gap(shapes[neighbor],shapes[window])]))
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={p.relative_to(root).as_posix():sha256(p.read_bytes()).hexdigest() for p in root.rglob('*.glb')}
    assert len(hashes)==10
    (GENERATED/'architecture-ship-dispense-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,scope='Open pose simulated. Adjacent full-height shutter/window overlap remains outside the two counter bays. Vendor marker requires spawned context.'),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
