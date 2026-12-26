"""Ray-test the full painted face of every south-facing Hunter hull screen."""
import argparse
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED,HULL
from author_redux_coverage import Sources
from measure_architecture_hunter_gallery import CENTER
from planet_placed_glb_check import placed_meshes


def main(meshes,out,crew=False):
    survey = 'architecture-hunter-crew-monitors.json' if crew else 'architecture-hunter-console-ensembles.json'
    rows=json.loads((GENERATED/survey).read_bytes())['placements']
    targets=[r for r in rows if r['context'].startswith('Hull') and r['spriteDirectionOverride']=='South']
    art=Sources()
    samples=[]
    for path in sorted({r['path'] for r in targets}):
        _,records=scene.read_map(bm.ROOT/path)
        for mode in ('region','whole'):
            nodes,trace=placed_meshes(meshes/(Path(path).stem+'-'+mode+'.glb'))
            for r in (v for v in targets if v['path']==path):
                x,y=r['position']
                dx,dy=r['spriteOffset']
                state=r['visibleLayers'][0]['state']
                source = r['stockSprite']['sprite'] if crew else SOURCE
                image=np.asarray(art.frame(source,state))
                yy,xx=np.where(image[:,:,3]>0)
                cx=x+dx
                center_height=CENTER+dy-23/32
                points=np.c_[cx+(xx-15.5)/32,center_height+(15.5-yy)/32]
                candidates=[]
                missing=[]
                for uid,record in records.items():
                    if not record['prototype'].startswith(HULL):
                        continue
                    transform=record['components']['Transform']
                    hx,hy=scene.finite_vector(transform['pos'])
                    if (transform['parent']!=r['savedGrid'] or abs(hy-y-1)>.01 or
                            hx+.5<=points[:,0].min() or hx-.5>=points[:,0].max()):
                        continue
                    if uid not in nodes:
                        missing.append(uid)
                        continue
                    node=nodes[uid]
                    px,h,z=node['translation']
                    front,_=trace(node,points-[px,h],front=True,highest=True)
                    candidates.append((uid,front+z))
                assert candidates
                depths=np.max([v for _,v in candidates],axis=0)
                hit=np.isfinite(depths)
                relative=np.round(-depths[hit]-y,6)
                levels,counts=np.unique(relative,return_counts=True)
                crew_pad = {}
                if crew:
                    pad = (xx>=12)&(xx<20)&(yy>=5)&(yy<10)
                    assert int(pad.sum()) == 40 and hit[pad].all()
                    crew_pad = dict(padEdges=[12,5,20,10], padSamples=40,
                                    padDepths=sorted(set(np.round(-depths[pad]-y,6))),
                                    unbackedPixels=list(map(list,zip(xx[~hit].tolist(),yy[~hit].tolist()))))
                samples.append(dict(path=path,uid=r['uid'],prototype=r['prototype'],state=state,mode=mode,
                                    centerElevation=center_height,opaque=len(xx),backed=int(hit.sum()),
                                    hullDepthFromPivot=dict(zip(map(str,levels),map(int,counts))),
                                    candidateHulls=[u for u,_ in candidates],missingHulls=missing,**crew_pad))
    normalized=lambda mode:[r|{'mode':''} for r in samples if r['mode']==mode]
    assert normalized('region')==normalized('whole') and len(samples)==2*len(targets)
    out.write_text(json.dumps(dict(placements=samples,note='The common height of 1.46 tiles at the 23-pixel source offset is inferred. Height follows each saved vertical offset; depth rays use the exported hull surfaces.'),indent=2)+'\n')
    print(len(targets),'screens;',sum(r['backed']==r['opaque'] and not r['missingHulls'] for r in normalized('region')),'fully backed')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--crew',action='store_true')
    args=parser.parse_args()
    main(args.meshes,args.out,args.crew)
