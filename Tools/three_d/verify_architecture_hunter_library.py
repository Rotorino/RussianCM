"""Inspect storage fill artwork and saved library neighbors in both export modes."""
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
from verify_architecture_ship_computers import area


def paint(model,state,node,trace,art,lift):
    source=model['referenceRsi']
    image=art.frame(source,state)
    shelf=state.startswith('book-')
    if shelf:
        image=Image.alpha_composite(art.frame(source,'book-0'),image)
    pixels=np.array(image)
    y,x=np.where(pixels[:,:,3]>0)
    if shelf:
        _,colors=trace(node,np.c_[(x-15.5)/32,(31.5-y)*.05+lift],front=True,highest=True)
        assert np.array_equal(colors,pixels[y,x]),(state,lift)
    else:
        for front,mask in ((True,y>=25),(False,y<25)):
            height=(28.5-y)*.03 if front else (y-15.5)/40
            _,colors=trace(node,np.c_[(x[mask]-15.5)/40,height[mask]],front=front,highest=True)
            assert np.array_equal(colors,pixels[y[mask],x[mask]]),(state,front)
    return len(x)


def main(out):
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_library.yml')
            for m in group if m['type']=='cmu3DModel'}
    art=Sources()
    frames=[]
    for model,m in models.items():
        for state in m['spriteStates']:
            nodes,trace=placed_meshes(out/(model+'.glb'),standalone=True,scene_name=state)
            count=paint(m,state,nodes[None],trace,art,.054 if model.endswith('RaisedDeck') else 0)
            frames.append(dict(model=model,state=state,pixels=count))
    checks=[]
    rows=json.loads((GENERATED/'architecture-hunter-remaining.json').read_bytes())['placements']
    rows=[r for r in rows if 'Bookcase' in r['prototype'] or 'PaperBin' in r['prototype']]
    for mode in ('region','whole'):
        f=out/f'huntership_lower-{mode}.glb'
        nodes,trace=placed_meshes(f)
        solids=bounds(f.read_bytes())
        for r in rows:
            u=r['uid']
            model=nodes[u]['extras']['modelId']
            body=solids[u]
            bottom=round(float(body[:,0,1].min()),6)
            expected={100003:.054,100004:0,100005:.054,101880:.862,101881:.862}
            assert bottom==expected[u],(u,bottom)
            state={100003:'book-3',100004:'book-3',100005:'book-4'}.get(u,'paper_bin1')
            count=paint(models[model],state,nodes[u],trace,art,bottom-nodes[u]['translation'][1])
            gaps={}
            contacts={}
            for k,b in solids.items():
                if k==u:
                    continue
                span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                gap=-span.min(axis=2).max()
                assert gap>=-1e-6,(u,k,gap)
                gaps[k]=round(float(gap),6)
                bearing=(span[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(body[:,None,0,1]-b[None,:,1,1]-(.002 if k==103849 else 0))<=1e-6)
                if bearing.any():
                    contacts[k]=area(body,b,bearing)
            if bottom:
                assert contacts.get({100003:102588,100005:102589}.get(u,103849),0)>0
            if u in (100003,100005):
                assert gaps[{100003:103449,100005:103444}[u]]>0
            checks.append(dict(path=r['path'],uid=u,mode=mode,gaps=gaps,state=state,pixels=count,contacts=contacts,bottom=bottom,
                               missing=[v for v in r['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==10
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/'architecture-hunter-library-review.json').write_text(
        json.dumps(dict(placements=checks,frames=frames,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
