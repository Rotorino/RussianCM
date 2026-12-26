"""All five stock command mounts and a separate open-leaf replay."""
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_command_case import COMMAND_CASE,RSI
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds

WALLS={740:2179,1615:3235,5616:12561,7340:13355,43867:43868}


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-command-case'
    art=Sources()
    doc=json.loads((GENERATED/'architecture-ship-mounted.json').read_bytes())
    rows=[r for r in doc['placements'] if r['prototype'].startswith('CMLockerCMDCabinet')]
    assert len(rows)==len(WALLS)
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for opened in (False,True):
            for mode in ('region','whole'):
                f=(out/'open' if opened else out)/f'{Path(path).stem}-{mode}.glb'
                nodes,trace=placed_meshes(f)
                solids=bounds(f.read_bytes())
                for r in rows:
                    if r['path']!=path:
                        continue
                    u=r['uid']
                    assert nodes[u]['extras']['modelId']==COMMAND_CASE
                    x,y,_=r['world']
                    assert np.allclose(nodes[u]['translation'],[x,0,-y])
                    state='open' if opened else 'unlocked' if u==43867 else 'locked'
                    im=art.frame(RSI,'base')
                    if not opened:
                        for layer in ('closed',state):
                            im=Image.alpha_composite(im,art.frame(RSI,layer))
                    source=np.array(im)
                    py,px=np.where(source[:,:,3]>0)
                    if opened:
                        # Exclude only the column covered by the actual leaf hinge.
                        keep=px>=8
                        py,px=py[keep],px[keep]
                    _,paint=trace(nodes[u],np.c_[(px-15.5)/32,1.62+(24.5-py)/32],front=True,highest=True)
                    assert np.array_equal(source[py,px],paint),(u,state,np.any(source[py,px]!=paint,axis=1).sum())
                    body=solids[u]
                    assert abs(body[:,0,1].min()-1.62)<1e-6
                    assert (body[:,1,2].max()+y>1.1)==opened
                    gaps={}
                    for k,b in solids.items():
                        if k==u:
                            continue
                        span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                        gap=float(-span.min(axis=2).max())
                        assert gap>=-1e-6,(u,k,state,gap)
                        gaps[k]=round(gap,6)
                    assert gaps[WALLS[u]]==0
                    if u==1615:
                        assert gaps[290]>0
                    if u==5616:
                        contents=r['components']['ContainerContainer']['containers']['entity_storage']
                        assert contents['ents']==[5617,5618] and not contents['showEnts'] and contents['occludes']
                        assert not set(contents['ents']).intersection(nodes)
                    checks.append(dict(path=path,mode=mode,uid=u,state=state,wall=WALLS[u],pixels=len(px),gaps=gaps,
                                       missing=[n for n in r['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==20
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={p.relative_to(out).as_posix():sha256(p.read_bytes()).hexdigest() for p in out.rglob('*.glb')}
    assert len(hashes)==18
    (GENERATED/'architecture-ship-command-case-review.json').write_text(json.dumps(
        dict(placements=checks,exports=hashes,openPose='Separate simulated owner state'),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
