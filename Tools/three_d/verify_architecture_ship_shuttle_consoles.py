"""Sample the three printed planes and opposing shuttle facings in both mesh paths."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
import build_models as bm
from planet_placed_glb_check import placed_meshes
from verify_architecture_colmartech_clothing import bounds


def check(node,trace,image,reverse):
    source=np.asarray(image)
    sign=-1 if reverse else 1
    total=0
    for band,start,end in (('display',0,14),('deck',14,26),('grille',26,32)):
        y,x=np.where(source[start:end,:,3]>0)
        u=sign*(x-15.5)/32
        if band=='deck':
            _,paint=trace(node,np.c_[u,sign*(-.158+.498*(y+.5)/12)],highest=True)
        else:
            h=.72+((13.5 if start==0 else -.5)-y)/32
            _,paint=trace(node,np.c_[u,h],front=True,highest=not reverse,lowest=reverse)
        assert np.array_equal(paint,source[start+y,x]),(band,reverse,np.count_nonzero(np.any(paint!=source[start+y,x],axis=1)))
        total+=len(x)
    return total


def main(out,*,relief=False):
    family='ship_relief_consoles' if relief else 'ship_shuttle_consoles'
    stem=family.replace('_','-')
    art=Sources()
    models={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/f'colony_architecture_{family}.yml')
            for m in group if m['type']=='cmu3DModel'}
    rows=json.loads((GENERATED/f'architecture-{stem}.json').read_bytes())['placements']
    counts={}
    frames={}
    for name,m in models.items():
        nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True)
        counts[name]=check(nodes[None],trace,art.frame(m['referenceRsi'],m['referenceState']),False)
        state=m['referenceState']
        delays=m['spriteStates'][state]['delays']
        if len(delays)>1:
            for i,dt in enumerate(delays):
                nodes,trace=placed_meshes(out/(name+'.glb'),standalone=True,animation=state,seconds=sum(delays[:i])+dt/2)
                frames[f'{name}/{i}']=check(nodes[None],trace,art.frame(m['referenceRsi'],state,0,i),False)
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=out/f'{Path(path).stem}-{mode}.glb'
            nodes,trace=placed_meshes(f)
            solids=bounds(f.read_bytes())
            for row in rows:
                if row['path']!=path:
                    continue
                uid=row['uid']
                node=nodes[uid]
                name=node['extras']['modelId']
                m=models[name]
                assert row['prototype'] in m['sourcePrototypes']
                x,y,yaw=row['world']
                assert np.allclose(node['translation'],[x,0,-y],atol=.000001)
                assert check(node,trace,art.frame(m['referenceRsi'],m['referenceState']),abs(yaw)>3)==counts[name]
                body=solids[uid]
                assert np.isclose(body[:,0,1].min(),0)
                gaps={}
                for k,b in solids.items():
                    if k==uid:
                        continue
                    span=np.minimum(body[:,None,1],b[None,:,1])-np.maximum(body[:,None,0],b[None,:,0])
                    gap=-span.min(axis=2).max()
                    assert gap>=-.000001,(path,uid,k,gap)
                    gaps[k]=round(float(gap),6)
                checks.append(dict(path=path,uid=uid,model=name,mode=mode,gaps=gaps,
                                   missing=[v for v in row['neighbors'] if v['uid'] not in nodes]))
    assert len(checks)==(8 if relief else 34)
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in out.glob('*.glb')}
    (GENERATED/f'architecture-{stem}-review.json').write_text(
        json.dumps(dict(placements=checks,pixels=counts,exports=hashes,**(dict(frames=frames) if frames else {})),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--relief',action='store_true')
    args=parser.parse_args()
    main(args.out,relief=args.relief)
