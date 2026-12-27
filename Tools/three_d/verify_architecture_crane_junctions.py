"""Check the three new rail junctions against the actual placement and every source facing."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np
import build_models as bm
import inventory
import scene
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_traversal_ladders import read_neighborhood


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_crane_junctions.yml')
    refs = {m['referencePrototype'] for m in models}
    inv = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults = {p:inventory.component_map(resolver.resolve(p)) for p in refs}
    art = Sources()
    samples = np.array([((x-15.5)/32,(y-15.5)/32) for y in range(32) for x in range(32)])
    by_id = {m['id']:m for m in models}
    def check(m,root,trace):
        frame = art.frame(m['referenceRsi'],m['referenceState'],m['referenceDirection'])
        pixels = np.array(frame).reshape(-1,4)
        visible = pixels[:,3]>0
        root.pop('rotation',None)
        top,color = trace(root,samples)
        assert np.array_equal(color[visible],pixels[visible]) and np.array_equal(np.isfinite(top),visible)
        assert np.allclose(top[visible],np.where(pixels[visible,0]>pixels[visible,1],2.965,3.02))
    raws = {}
    for m in models:
        raw = bm.glb_bytes(m)
        name = m['id']+'.glb'
        raws[name] = raw
        path = args.output/name
        path.write_bytes(raw)
        roots,trace = placed_meshes(path,standalone=True)
        check(m,roots[None],trace)
    count = Counter()
    for row in inv['maps']:
        if not refs.intersection(row['prototypeCounts']):
            continue
        path = bm.ROOT/row['path']
        header,recs = read_neighborhood(path,refs,inv,args.output/'map.yml')
        sc = scene.build_scene(header,recs,inv,models,defaults)
        sc['map']['path'] = row['path']
        sc['instances'] = [e for e in sc['instances'] if e['prototype'] in refs]
        sc['tiles'] = []
        for whole in (False,True):
            raw,_ = export_region(sc,models,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            file = args.output/(path.stem+('-whole' if whole else '-region')+'.glb')
            file.write_bytes(raw)
            roots,trace = placed_meshes(file)
            assert len(roots)==len(sc['instances'])
            for e in sc['instances']:
                assert e['matchKind']=='exact' and e['modelId'] in by_id
                root = roots[e['id']]
                x,y,z = e['position']
                assert math.dist(root['translation'],[x,z,-y])<1e-5
                check(by_id[e['modelId']],root,trace)
                if not whole:
                    count[e['prototype']]+=1
    assert count=={'RMCOverheadCraneTrack3':13,'RMCOverheadCraneTrack12':13,'RMCOverheadCraneTrack7':1}
    hashes = json.dumps({n:sha256(v).hexdigest() for n,v in raws.items()},sort_keys=True,indent=2)
    folder = args.output.parent/('crane_junctions-'+sha256(hashes.encode()).hexdigest()[:12])
    folder.mkdir(exist_ok=True)
    for name,raw in [*raws.items(),('snapshot.json',hashes.encode())]:
        if (folder/name).exists():
            assert (folder/name).read_bytes()==raw
        else:
            (folder/name).write_bytes(raw)
    print(folder,count)


if __name__=='__main__':
    main()
