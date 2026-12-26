"""Check the assembled throne against its two RSI frames, deck overlays and aft wall."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import inventory
import scene
from author_architecture_hunter_throne import BASE, CROWN, DECK, RSI
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes

MAP = 'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip/huntership_upper.yml'


def main(out):
    out.mkdir(exist_ok=True, parents=True)
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    header,records = scene.read_map(bm.ROOT/MAP)
    targets = {r['prototype']:i for i,r in records.items() if r['prototype'] in (BASE,CROWN)}
    assert set(targets)=={BASE,CROWN}
    center = targets[BASE]
    xf = records[center]['components']['Transform']
    assert records[targets[CROWN]]['components']['Transform']==xf
    x,y = scene.finite_vector(xf['pos'])
    nearby = set()
    for uid,record in records.items():
        transform = record['components'].get('Transform',{})
        if transform.get('parent')!=xf['parent']:
            continue
        a,b = scene.finite_vector(transform.get('pos','0,0'))
        if abs(a-x-.5)<=1 and abs(b-y-.25)<=1.5:
            nearby.add(uid)
    selected = {records[u]['prototype'] for u in nearby}
    files = []
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        body = path.read_bytes()
        if any(ref.encode() in body for ref in selected):
            files.extend(bm.model_files(path))
    ids = {m['id'] for _,rows in files for m in rows if selected.intersection(m.get('sourcePrototypes',[]))}
    models = bm.load_models(parsed_files=files, scene_model_ids=ids)
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults = {ref:inventory.component_map(resolver.resolve(ref)) for ref in selected}
    for owner,offset in ((BASE,(.5,.25)),(CROWN,(.5,1.25))):
        sprite = defaults[owner]['Sprite']
        assert scene.finite_vector(sprite['offset'])==offset and sprite['overrideDir']=='South'
        assert sprite['layers']==[dict(state='bone_throne_top' if owner==CROWN else 'bone_throne')]
    records = {u:r for u,r in records.items() if u in nearby or 'Map' in r['components'] or 'MapGrid' in r['components']}
    data = scene.build_scene(header,records,catalog,models,defaults)
    data['instances'] = [e for e in data['instances'] if e['id'] in nearby]
    data['map']['path'] = MAP
    data['tiles'] = []
    report = dict(path=MAP, position=xf['pos'], owners=targets, exports={})
    art = Sources()
    for mode in ('region','whole'):
        raw,_ = export_region(data,models,[0,0,0],100000,False,False,all_levels=True,whole_scene=mode=='whole')
        file = out/(mode+'.glb')
        file.write_bytes(raw)
        roots,trace = placed_meshes(file)
        counts = {}
        for owner,state,height in ((CROWN,'bone_throne_top',2),(BASE,'bone_throne',1)):
            node = roots[targets[owner]]
            assert node['extras']['matchKind']=='exact'
            assert np.allclose(node['translation'],[x+.5,0,-y-.25])
            pts = np.array([((px-15.5)/32,DECK+height-(py+.5)/32) for py in range(32) for px in range(32)])
            _,rgba = trace(node,pts,front=True,highest=True)
            expected = np.array(art.frame(RSI,state)).reshape(-1,4)
            mask = expected[:,3]>0
            assert np.array_equal(rgba[:,3],expected[:,3]) and np.array_equal(rgba[mask],expected[mask])
            counts[state] = int(mask.sum())
        # Sample the footprint of both sides of the plinth over the actual adjacent floor overlays.
        seat = roots[center]
        pts = np.array([(a/64,b/64) for a in range(-32,33) for b in range(-16,17)])
        underside,_ = trace(seat,pts,underside=True,lowest=True)
        feet = pts[np.isclose(underside,DECK)]
        assert len(feet)>0
        overlays = [u for u in roots if u not in targets.values() and 'HunterTile2' in records[u]['prototype']]
        assert len(overlays)==2
        heights = []
        for uid in overlays:
            delta = np.array(roots[uid]['translation'])-seat['translation']
            top,_ = trace(roots[uid],feet-delta[[0,2]],highest=True)
            heights.append(top+delta[1])
        assert np.allclose(np.max(heights,axis=0),DECK)
        for uid in set(roots)-set(targets.values()):
            delta = np.array(roots[uid]['translation'])-seat['translation']
            high,_ = trace(roots[uid],pts-delta[[0,2]],highest=True)
            assert not np.any(high+delta[1]>underside+1e-5),(uid,mode)
        report['exports'][mode] = dict(sha256=sha256(raw).hexdigest(),paintedPixels=counts,
                                       deckContactSamples=len(feet),floorUids=overlays,
                                       neighboringMeshes=sorted(set(roots)-set(targets.values())),
                                       neighboringEntitiesWithoutMesh=sorted(nearby-set(roots)))
    (out/'review.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(report)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
