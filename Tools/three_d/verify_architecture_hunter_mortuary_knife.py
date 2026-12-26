"""Test the existing Hunter shelf knife at the saved mortuary display in both case poses."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_mortuary_underbodies import boxes


def main(shelf_dir, case_dir):
    gallery = json.loads((GENERATED/'architecture-hunter-gallery-inventory.json').read_bytes())['mounts']
    target, = [r for r in gallery if r['uid']==204102 and r['path'].endswith('/huntership.yml')]
    inventory = json.loads((GENERATED/'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
    case, = [r for r in inventory if any(p['uid']==target['uid'] for p in r['projectedProps'])]
    _,records = scene.read_map(bm.ROOT/target['path'])
    knife_pos, case_pos = (records[u]['components']['Transform'] for u in (target['uid'], case['uid']))
    assert knife_pos['pos']==case_pos['pos'] and knife_pos['parent']==case_pos['parent']
    donors = bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_shelf_equipment.yml')
    donor = next(m for _,group in donors for m in group if m.get('referenceRsi')==target['source']
                 and m.get('referenceState')==target['state'] and m['referenceDirection']==0 and m.get('referenceTint','#FFFFFF')=='#FFFFFF')
    mesh = shelf_dir/(donor['id']+'.glb')
    digest=sha256(mesh.read_bytes()).hexdigest()
    provenance=json.loads((GENERATED/'architecture-hunter-shelf-equipment-review.json').read_bytes())
    assert provenance['snapshot'][mesh.name]==digest
    roots,trace=placed_meshes(mesh,standalone=True)
    rgba=np.asarray(Sources().frame(target['source'],target['state']))
    h,w=rgba.shape[:2]
    yy,xx=np.indices((h,w))
    points=np.c_[((xx-(w-1)/2)/32).ravel(),((yy-(h-1)/2)/32).ravel()]
    _,paint=trace(roots[None],points,highest=True)
    mask=rgba[:,:,3].ravel()>0
    assert np.array_equal(paint[mask],rgba.reshape(-1,4)[mask]) and not paint[~mask,3].any()
    # Compare meshes in the case coordinate system. Both original offsets are rounded source pixels.
    dx,dy = np.rint(32*np.array(target['offset']))/32-np.rint(32*np.array(scene.finite_vector(case['offset'])))/32
    knife = boxes(mesh)+[dx,0,-dy]
    root_y = []
    checks = []
    for state in ('sarcophagus1','sarcophagus0'):
        host_file=case_dir/('CMU3DHunterMortuaryCase'+case['direction']+'-'+state+'.glb')
        host=boxes(host_file)
        spans=np.minimum(knife[:,None,1],host[None,:,1])-np.maximum(knife[:,None,0],host[None,:,0])
        under=(spans[:,:,0]>1e-6)&(spans[:,:,2]>1e-6)
        heights=host[None,:,1,1]-knife[:,None,0,1]
        z=float(heights[under].max())
        resting=under & np.isclose(heights,z,atol=1e-6)
        area=float((spans[:,:,0]*spans[:,:,2])[resting].sum())
        assert abs(area-mask.sum()/1024)<1e-6
        actual=knife+[0,z,0]
        overlap=np.minimum(actual[:,None,1],host[None,:,1])-np.maximum(actual[:,None,0],host[None,:,0])
        assert not (overlap>1e-6).all(axis=2).any()
        root_y.append(z)
        checks.append(dict(state=state,model=host_file.name,sha256=sha256(host_file.read_bytes()).hexdigest(),
                           height=round(z,7),contactArea=round(area,8),paintedPixels=int(mask.sum()),intersectionPairs=0))
    assert np.isclose(*root_y)
    report=dict(path=target['path'],uid=target['uid'],caseUid=case['uid'],source=target['source'],state=target['state'],
                savedOffset=target['offset'],donor=mesh.name,donorSha256=digest,checks=checks,
                note='The saved case and display are separate entities. This private reconstruction places the donor mesh on the case cover. Native support selection remains unverified.')
    (case_dir/'knife-fit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(checks)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('shelf_dir',type=Path)
    p.add_argument('case_dir',type=Path)
    main(**vars(p.parse_args()))
