"""Verify every painted couch module, its saved stock direction, and the placed GLB pixels."""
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_sectional_couches.yml')
    source = Sources()
    images = {}
    raws = {}
    for model in models:
        ref,d = model['referencePrototype'],model['referenceDirection']
        images[ref,d] = np.asarray(source.frame(model['referenceRsi'],model['referenceState'],d)).reshape(-1,4)
        raws[model['id']+'.glb'] = bm.glb_bytes(model)
    hashes = json.dumps({name:sha256(raw).hexdigest() for name,raw in raws.items()},indent=2,sort_keys=True)
    folder = args.output.parent/('sectional_couches-'+sha256(hashes.encode()).hexdigest()[:12])
    folder.mkdir(exist_ok=True)
    samples = np.array([((x-15.5)/32,(y-15.5)/32) for y in range(32) for x in range(32)])
    def check(file,poses,standalone):
        roots,trace = placed_meshes(file,standalone=standalone)
        assert roots.keys()==poses.keys()
        for uid,key in poses.items():
            _,paint = trace(roots[uid],samples)
            expected = images[key]
            assert np.array_equal(paint[:,3],expected[:,3]) and np.array_equal(paint[paint[:,3]>0],expected[expected[:,3]>0]), (file,uid,key)
    for model in models:
        name = model['id']+'.glb'
        file = folder/name
        if file.exists():
            assert file.read_bytes()==raws[name]
        else:
            file.write_bytes(raws[name])
        check(file,{None:(model['referencePrototype'],model['referenceDirection'])},True)
    refs = {r for r,d in images}
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults = {ref:inventory.component_map(resolver.resolve(ref)) for ref in refs}
    for ref in refs:
        sprite = defaults[ref]['Sprite']
        assert sprite.get('noRot') and sprite.get('offset','0,0').replace(' ','')=='0,0' and sprite.get('color','#FFFFFF').upper()=='#FFFFFF'
        assert all(m['referenceRsi']==sprite['sprite'] and m['referenceState']==sprite['state'] for m in models if m['referencePrototype']==ref)
    inv = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    inv['prototypes'] = [p for p in inv['prototypes'] if p['id'] in refs]
    counts = Counter()
    for entry in inv['maps']:
        if not refs.intersection(entry['prototypeCounts']):
            continue
        path = bm.ROOT/entry['path']
        header,records = scene.read_map(path,inv.get('mapPrototypeMigrations'))
        targets = {k for k,r in records.items() if r['prototype'] in refs}
        keep = set(targets)
        for uid in targets:
            par = records[uid]['components'].get('Transform',{}).get('parent')
            while par in records and par not in keep:
                keep.add(par)
                par = records[par]['components'].get('Transform',{}).get('parent')
        rec = {k:records[k] for k in keep}
        for r in rec.values():
            if 'MapGrid' in r['components']:
                r['components']['MapGrid']['chunks'] = {}
        sc = scene.build_scene(header,rec,inv,models,defaults)
        sc['map']['path'] = str(path)
        sc['tiles'] = []
        sc['instances'] = [e for e in sc['instances'] if e['id'] in targets]
        poses = {}
        for e in sc['instances']:
            turn = round(e['yaw']/(math.pi/2))
            assert abs(e['yaw']-turn*math.pi/2)<1e-6
            d = (0,2,1,3)[turn%4]
            assert e['matchKind']=='exact' and e['sourceDirection']==d
            poses[e['id']] = e['prototype'],d
            counts[e['prototype']] += 1
        assert poses.keys()==targets
        for whole in (True,False):
            raw,_ = export_region(sc,models,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            file = args.output/(path.stem+('-whole' if whole else '-region')+'.glb')
            file.write_bytes(raw)
            check(file,poses,False)
        print(path.name,len(targets),flush=True)
    assert sum(counts.values())==61 and set(counts)==refs
    (folder/'snapshot.json').write_text(hashes,encoding='utf-8')
    print(folder,counts)


if __name__=='__main__':
    main()
