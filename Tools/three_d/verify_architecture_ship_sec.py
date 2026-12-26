"""Check the shared equipment case, light masks, maintenance panel and saved neighbors."""
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_sec import ID,SRC,REFS
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
from verify_architecture_ship_vendors import check


def main():
    out=Path(os.environ['TEMP'])/'cmu-architecture-ship-sec'
    survey=json.loads((GENERATED/'architecture-ship-sec.json').read_bytes())
    art=Sources()
    shell=art.frame(SRC,'off')
    blank=Image.new('RGBA',shell.size)
    frames={}
    for entry in art.metadata[SRC]['states']:
        state=entry['name']
        delays=entry.get('delays',[[1]])[0]
        for i,dt in enumerate(delays):
            opts=dict(animation=state,seconds=sum(delays[:i])+dt/2) if len(delays)>1 else dict(scene_name=state)
            nodes,trace=placed_meshes(out/(ID+'.glb'),standalone=True,**opts)
            overlay=art.frame(SRC,state,0,i)
            combined=overlay if state in ('off','broken') else Image.alpha_composite(shell,overlay)
            mask=overlay if state.endswith('-unshaded') else blank
            frames[f'{state}/{i}']=check(nodes[None],trace,combined,mask)
    assert len(frames)==8
    checks=[]
    for mode in ('region','whole'):
        for row in survey['placements']:
            path=row['path']
            assert row['prototype'] in REFS
            assert sha256((bm.ROOT/path).read_bytes()).hexdigest()==survey['sources'][path]
            p=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(p)
            solids=bounds(p.read_bytes())
            u=row['uid']
            x,y,yaw=row['world']
            node=nodes[u]
            assert node['extras']['modelId']==ID
            lift=.037 if u==26996 else 0
            shift=.302 if u==9683 else 0
            assert np.allclose(node['translation'],[x,lift,-y+shift]),node['translation']
            # The saved prototype declares two off layers and the visible panel.
            cover=art.frame(SRC,'panel')
            image=Image.alpha_composite(shell,cover)
            stock=np.asarray(image)
            yy,xx=np.where(stock[:,:,3]>0)
            xy=np.c_[(xx-15.5)/32,(31.5-yy)/24]
            _,paint=trace(node,xy,front=True,highest=True)
            assert np.array_equal(paint,stock[yy,xx])
            _,lit=trace(node,xy,front=True,highest=True,unlit_only=True)
            assert np.array_equal(lit,np.asarray(shell)[yy,xx])
            body=solids[u]
            gaps={}
            for k,b in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=float(-span.min(axis=2).max())
                assert gap>=-1e-6,(u,k,gap)
                if round(gap,6)<1:
                    gaps[k]=round(gap,6)
            if u in (26996,9683):
                assert gaps[3322 if u==26996 else 12813]==.002
            checks.append(dict(path=path,mode=mode,uid=u,gaps=gaps,lift=lift,shift=shift,
                missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert len(checks)==8 and [r|{'mode':'whole'} for r in checks[:4]]==checks[4:]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in out.glob('*.glb')}
    (GENERATED/'architecture-ship-sec-review.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,frames=frames),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
