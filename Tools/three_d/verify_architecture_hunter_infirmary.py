"""Inspect infirmary layers and saved neighbors in both export modes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds



def paint(model,state,node,trace,art):
    source=model['referenceRsi']
    image=art.frame(source,state)
    if state.endswith('-occupied'):
        image=Image.alpha_composite(art.frame(source,state.replace('occupied','empty')),image)
    pixels=np.asarray(image)
    y,x=np.where(pixels[:,:,3]>0)
    scale=.055 if model['id']=='CMU3DHunterIVStand' else .04
    _,colors=trace(node,np.c_[(x-15.5)/32,(image.height-y-.5)*scale],front=True,highest=True)
    assert np.array_equal(colors,pixels[y,x]),state
    return len(x)


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_infirmary.yml')
            for m in group if m['type']=='cmu3DModel'}
    art=Sources()
    frames=[]
    for model,m in models.items():
        for state in m['spriteStates']:
            nodes,trace=placed_meshes(out/(model+'.glb'),standalone=True,scene_name=state)
            count=paint(m,state,nodes[None],trace,art)
            frames.append(dict(model=model,state=state,pixels=count))
    checks=[]
    rows=json.loads((GENERATED/'architecture-hunter-remaining.json').read_bytes())['placements']
    rows=[r for r in rows if 'CryoPod' in r['prototype'] or 'BaseMachinePowered' in r['prototype']]
    for path in sorted({r['path'] for r in rows}):
      for mode in ('region','whole'):
        f=out/f'{Path(path).stem}-{mode}.glb'
        nodes,trace=placed_meshes(f)
        solids=bounds(f.read_bytes())
        for r in rows:
            if r['path']!=path:
                continue
            u=r['uid']
            model=nodes[u]['extras']['modelId']
            body=solids[u]
            bottom=round(float(body[:,0,1].min()),6)
            assert bottom==0,(u,bottom)
            state='pred_cell' if 'CryoPod' in r['prototype'] else 'base'
            count=paint(models[model],state,nodes[u],trace,art)
            gaps={}
            for k,b in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=-span.min(axis=2).max()
                assert gap>=-1e-6,(u,k,gap)
                gaps[k]=round(float(gap),6)
            if u==103475:
                assert gaps[101874]>0
            if u in (203800,203801):
                assert gaps[203801 if u==203800 else 203800]>0
            checks.append(dict(path=r['path'],uid=u,mode=mode,gaps=gaps,state=state,pixels=count,bottom=bottom,
                               missing=[v for v in r['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==10
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-hunter-infirmary-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
