"""Stock charger light clocks, cover and real saved worktops in both export modes."""
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_cells import SRC,REF,ID
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,image,mask):
    stock=np.asarray(image)
    y,x=np.where(stock[:,:,3]>0)
    xy=np.c_[(x-15.5)/32,(20.5-y)/32]
    _,paint=trace(node,xy,front=True,highest=True)
    assert np.array_equal(paint,stock[y,x])
    _,lit=trace(node,xy,front=True,highest=True,unlit_only=True)
    expected=np.asarray(mask)[y,x].copy()
    # The original lamp retains RGB from the case in pixels with zero alpha.
    expected[expected[:,3]==0]=0
    assert np.array_equal(lit,expected)
    return dict(samples=len(y),lit=int(np.count_nonzero(lit[:,3])))


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-cells'
    survey=json.loads((GENERATED/'architecture-ship-power-water.json').read_bytes())
    selected=[r for r in survey['placements'] if r['prototype']==REF]
    art=Sources()
    empty=art.frame(SRC,'empty')
    blank=Image.new('RGBA',empty.size)
    frames={}
    for entry in art.metadata[SRC]['states']:
        state=entry['name']
        if state.startswith('inhand-'):
            continue
        delays=entry.get('delays',[[1]])[0]
        for i,dt in enumerate(delays):
            opts=dict(animation=state,seconds=sum(delays[:i])+dt/2) if len(delays)>1 else dict(scene_name=state)
            nodes,trace=placed_meshes(out/(ID+'.glb'),standalone=True,**opts)
            overlay=art.frame(SRC,state,0,i)
            shell=art.frame(SRC,'full') if state in ('light-charged','light-charging') else empty
            image=overlay if state in ('empty','full') else Image.alpha_composite(shell,overlay)
            frames[f'{state}/{i}']=check(nodes[None],trace,image,overlay if state.startswith('light-') else blank)
    assert len(frames)==12
    checks=[]
    for mode in ('region','whole'):
        for path in sorted({r['path'] for r in selected}):
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==survey['sources'][path]
            p=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            for row in selected:
                if row['path']!=path:
                    continue
                u=row['uid']
                x,y,yaw=row['world']
                node=nodes[u]
                assert node['extras']['modelId']==ID
                assert node['translation'][::2]==[x,-y] and np.allclose(node['rotation'],[0,0,0,1])
                check(node,trace,empty,blank)
                body=solids[u]
                gaps={}
                supports=[]
                for k,b in solids.items():
                    if k==u:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=float(-span.min(axis=2).max())
                    assert gap>=-1e-6,(u,k,gap)
                    if round(gap,6)<1:
                        gaps[k]=round(gap,6)
                    if gap<.003 and 'Table' in nodes[k]['extras']['sourcePrototype']:
                        supports.append(k)
                assert len(supports)==1,(u,supports,gaps)
                if u==12416:
                    assert {5867,5868,5869,5870,5915}<=gaps.keys()
                checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,support=supports[0],
                    height=node['translation'][1],missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==24
    for regional,whole in zip(checks,checks[12:]):
        # Existing crowbar uses different geometry in the two paths. Preserve both measurements.
        gaps=dict(regional['gaps'])
        if regional['uid']==22568:
            assert gaps[5269]>=.027 and whole['gaps'][5269]>=.027
            gaps[5269]=whole['gaps'][5269]
        assert regional | {'mode':'whole','gaps':gaps} == whole
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-cells-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
