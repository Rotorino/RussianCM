"""Check all saved mug fill bands, countertop print, shelf depth and mess neighbors."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_ship_mug_rack import OUTPUT
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds
from sprite_states import saved_pose
import scene


def check(node,trace,art,src,state):
    image=art.frame(src,'mug-rack')
    if state!='mug-rack':
        image=Image.alpha_composite(image,art.frame(src,state))
    stock=np.array(image)
    y,x=np.where(stock[:,:,3]>0)
    for horizontal in (True,False):
        keep=(y<13)==horizontal
        px,py=x[keep],y[keep]
        v=(py-7.5)/22 if horizontal else (31.5-py)/20
        _,paint=trace(node,np.c_[(px-15.5)/32,v],front=not horizontal,highest=True)
        assert np.array_equal(paint,stock[py,px]),(state,horizontal,np.any(paint!=stock[py,px],axis=1).sum())
    return len(x)


def main(out):
    art=Sources()
    m,=[m for _,group in bm.model_files(OUTPUT) for m in group if m['type']=='cmu3DModel']
    src=m['referenceRsi']
    frames={}
    for state in m['spriteStates']:
        nodes,trace=placed_meshes(out/(m['id']+'.glb'),standalone=True,scene_name=state)
        frames[state]=check(nodes[None],trace,art,src,state)
    import inventory
    path=bm.ROOT/'Content.CMU/Resources/Prototypes/CMU14/Entities/Structures/Furniture/mug_rack.yml'
    defaults=inventory.component_map(inventory.load_yaml(path.read_bytes())[0])
    amounts={}
    for count,state in [(0,'mug-rack'),(1,'mugs-3'),(16,'mugs-3'),(17,'mugs-2'),(33,'mugs-2'),(34,'mugs-1'),(50,'mugs-1')]:
        actual,reason=saved_pose(m,defaults,{'CMUMugRack':{'amount':count}},scene.normalize_tint)
        assert actual==state,(count,actual,reason)
        amounts[count]=state
    row,=[r for r in json.loads((GENERATED/'architecture-ship-mounted.json').read_bytes())['placements']
          if r['prototype']=='CMUMugRack']
    checks=[]
    for mode in ('region','whole'):
        f=out/f"USSBushMultiZ0-{mode}.glb"
        nodes,trace=placed_meshes(f)
        solids=bounds(f.read_bytes())
        u=row['uid']
        x,y,_=row['world']
        assert np.allclose(nodes[u]['translation'],[x,0,-y])
        assert check(nodes[u],trace,art,src,'mugs-1')==frames['mugs-1']
        body=solids[u]
        assert abs(body[:,0,1].min())<1e-6
        gaps={}
        for k,b in solids.items():
            if k==u:
                continue
            span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
            gap=-span.min(axis=2).max()
            assert gap>=-1e-6,(k,gap)
            gaps[k]=round(float(gap),6)
        checks.append(dict(path=row['path'],uid=u,mode=mode,gaps=gaps,
                           missing=[n for n in row['neighbors'] if n['uid'] not in nodes]))
    assert checks[0]|{'mode':'whole'}==checks[1]
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-ship-mug-rack-review.json').write_text(
        json.dumps(dict(placements=checks,exports=hashes,frames=frames,amounts=amounts),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
