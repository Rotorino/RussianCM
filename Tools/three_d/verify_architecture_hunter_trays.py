"""Review the painted lip, growing bed, case feet and monitor clearances."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def main(out):
    rows=json.loads((GENERATED/'architecture-hunter-trays.json').read_bytes())['placements']
    model='CMU3DHunterGrowingTray'
    state='yautja_tray'
    standalone=out/(model+'.glb')
    nodes,trace=placed_meshes(standalone,standalone=True,scene_name=state)
    pixels=np.asarray(Sources().frame(rows[0]['sprite'],state))
    y,x=np.where(pixels[:,:,3]>0)
    for front,mask in ((True,y>=25),(False,y<25)):
        z=(30.5-y)*.12 if front else (y-20.5)*.09375
        _,paint=trace(nodes[None],np.c_[(x[mask]-15.5)/32,z[mask]],highest=True,front=front)
        assert np.array_equal(paint,pixels[y[mask],x[mask]]),front
    checks=[]
    files=[standalone]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            files.append(f)
            nodes,_=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for r in rows:
                if r['path']!=path:
                    continue
                u=r['uid']
                assert nodes[u]['extras']['modelId']==model
                body=solids[u]
                assert abs(body[:,0,1].min())<1e-6
                assert np.allclose(nodes[u]['translation'],[r['world'][0],0,-r['world'][1]])
                gaps={}
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=-span.min(axis=2).max()
                    assert gap>=-1e-6,(u,k,gap)
                    gaps[k]=round(float(gap),6)
                monitors=[v['uid'] for v in r['neighbors'] if v['delta']==[0,0] and 'Smallmonitor' in v['prototype']]
                assert all(gaps[k]>0 for k in monitors)
                checks.append(dict(path=path,uid=u,mode=mode,gaps=gaps,monitors=monitors,
                                   missing=[v for v in r['neighbors'] if v['uid'] not in nodes]))
    assert sum(len(r['monitors']) for r in checks)==4 and len(checks)==18
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in files}
    (GENERATED/'architecture-hunter-trays-review.json').write_text(
        json.dumps(dict(placements=checks,pixels=len(x),exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
