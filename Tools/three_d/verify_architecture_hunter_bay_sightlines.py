"""Test the forward grille against every painted point of its neighboring machine."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids


def intercepted(eye,targets,boxes):
    # Slab intersections along the finite segment from the eye to the painted face.
    blocked=np.zeros(len(targets),dtype=bool)
    directions=targets-eye
    for low,high in boxes:
        parallel=np.abs(directions)<1e-10
        inside=((eye>=low)&(eye<=high))|~parallel
        t=(np.array([low,high])[:,None,:]-eye)/np.where(parallel,1,directions)
        near=np.maximum(0,np.where(parallel,-np.inf,t.min(axis=0)).max(axis=1))
        far=np.minimum(1,np.where(parallel,np.inf,t.max(axis=0)).min(axis=1))
        blocked|=inside.all(axis=1)&(near<far-1e-7)
    return blocked


def main(directory):
    guards=json.loads((GENERATED/'architecture-hunter-bay-glass.json').read_bytes())['placements']
    overlap=json.loads((GENERATED/'architecture-hunter-generator-adjacent-machinery.json').read_bytes())['placements']
    checks=[]
    art=Sources()
    hashes={}
    for path in sorted({r['path'] for r in guards}):
        for mode in ('region','whole'):
            f=directory/f'{Path(path).stem}-{mode}.glb'
            raw=f.read_bytes()
            hashes[f.name]=sha256(raw).hexdigest()
            nodes,trace=placed_meshes(f)
            for site in (r for r in guards if r['path']==path and r['mode']==mode):
                uid=site['uid']
                record,=[r for r in overlap if r['mode']==mode and r['path']==path and r['uid']==uid]
                (grille,expected),=record['generatorOverlap'].items()
                grille=int(grille)
                target=nodes[uid]
                state='smes' if site['cables'] else 'blue'
                stock=np.asarray(art.frame('CMU14/HunterShip/obj/structures/machinery/yautja_machines.rsi',state))
                y,x=np.where(stock[:,:,3]>0)
                rays=np.c_[(x-15.5)/32,(31.5-y)/32+site['cableAtSouthEdge']]
                depth,paint=trace(target,rays,front=True,highest=True)
                assert np.array_equal(paint,stock[y,x])
                faces=np.c_[rays,depth]+target['translation']
                solids=exported_solids(raw,{i:nodes[i] for i in (grille,site['router'],uid)})
                vent=solids[grille]
                assert vent[:,0,1].min()>solids[uid][:,1,1].max()
                samples=[]
                for distance in (1.,2.):
                    eye=np.array(target['translation'])+[0,1.65,distance]
                    obstruction=intercepted(eye,faces,vent)
                    router=intercepted(eye,faces,solids[site['router']])
                    assert not obstruction.any() and not router.all()
                    samples.append(dict(distance=distance,grilleBlocked=int(obstruction.sum()),routerBlocked=int(router.sum())))
                checks.append(dict(path=path,mode=mode,uid=uid,grille=grille,painted=len(y),
                                   surveyOverlap=expected['rays'],sightlines=samples))
    assert len(checks)==20 and sum(r['surveyOverlap'] for r in checks)==3300
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    (GENERATED/'architecture-hunter-generator-sightlines.json').write_text(json.dumps(dict(
        placements=checks,exports=hashes,scope='The first-person base eye height is 1.65 tiles. Two south approach distances isolate grille and router occlusion of the painted machine faces. The separate glass report covers pane alpha. These geometric samples do not test traversal or the live renderer.'),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    main(parser.parse_args().directory)
