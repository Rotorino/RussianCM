"""Compare private Hunter chair GLBs against every stock facing, then replay every saved pivot."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

import numpy as np

import build_models as bm
import inventory
import scene
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshots',type=Path,nargs='+')
    args = parser.parse_args()
    refs = {}
    models = []
    source = Sources()
    for folder in args.snapshots:
        family = folder.name.rsplit('-',1)[0]
        rows = bm.load_models(bm.WORLD_SOURCE / f'colony_architecture_{family}.yml')
        hashes = json.loads((folder/'snapshot.json').read_bytes())
        assert set(hashes) == {m['id']+'.glb' for m in rows}
        for model in rows:
            file = folder/(model['id']+'.glb')
            assert sha256(file.read_bytes()).hexdigest()==hashes[file.name]
            assert bm.glb_bytes(model)==file.read_bytes()
            frame = source.frame(model['referenceRsi'],model['referenceState'],model['referenceDirection'])
            foot = frame.getbbox()[3]
            samples = np.array([((x-15.5)/32,(foot-y-.5)/32) for y in range(32) for x in range(32)])
            roots, trace = placed_meshes(file,standalone=True)
            _,pixels = trace(roots[None],samples,front=True)
            expected = np.asarray(frame).reshape(-1,4)
            assert np.array_equal(pixels,expected),model['id']
            refs[model['referencePrototype']] = model
        models.extend(rows)
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults = {ref:inventory.component_map(resolver.resolve(ref)) for ref in refs}
    inv = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    inv['prototypes'] = [p for p in inv['prototypes'] if p['id'] in refs]
    counted = Counter()
    for entry in inv['maps']:
        if not refs.keys() & entry['prototypeCounts'].keys():
            continue
        path = bm.ROOT/entry['path']
        header,records = scene.read_map(path,inv.get('mapPrototypeMigrations'))
        targets = {uid for uid,r in records.items() if r['prototype'] in refs}
        keep = set(targets)
        for uid in targets:
            parent = records[uid]['components'].get('Transform',{}).get('parent')
            while parent in records and parent not in keep:
                keep.add(parent)
                parent = records[parent]['components'].get('Transform',{}).get('parent')
        records = {uid:records[uid] for uid in keep}
        for record in records.values():
            if 'MapGrid' in record['components']:
                record['components']['MapGrid']['chunks'] = {}
        sc = scene.build_scene(header,records,inv,models,defaults)
        sc['map']['path'] = str(path)
        sc['tiles'] = []
        sc['instances'] = [e for e in sc['instances'] if e['id'] in targets]
        for e in sc['instances']:
            assert e['matchKind']=='exact'
            assert abs(math.remainder(e['renderYaw'],math.tau))<1e-6
            counted[e['prototype']] += 1
        for whole in (False,True):
            raw,_ = export_region(sc,models,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            doc = json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
            roots = {n['extras']['savedUid']:n for n in doc['nodes'] if 'savedUid' in n.get('extras',{})}
            assert roots.keys()==targets
            for e in sc['instances']:
                sprite = defaults[e['prototype']]['Sprite']
                dx,dy = scene.finite_vector(sprite.get('offset','0,0'))
                x,y,z = e['position']
                assert math.dist(roots[e['id']]['translation'],[x+dx,z,-y-dy])<1e-5
        print(path.name,len(targets),flush=True)
    assert set(counted)==refs.keys()
    print(sum(counted.values()),'placements;',len(models),'model profiles checked')


if __name__=='__main__':
    main()
