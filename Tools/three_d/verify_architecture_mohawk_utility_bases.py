"""Check empty utility slots, coincident vents and occupied fallback on Mohawk maps."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import build_models as bm
import inventory
import scene
from author_redux_coverage import Sources
from empty_utility_mount import MOHAWK_MODULES, RSI, STATE, SLOT, rejection
from export_scene import export_region
from planet_placed_glb_check import placed_meshes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    out = parser.parse_args().output
    out.mkdir(exist_ok=True,parents=True)
    files = [f for name in ('colony_architecture_mohawk_utility_bases.yml','cmu_map_owl_fixtures.yml')
             for f in bm.model_files(bm.WORLD_SOURCE/name)]
    modules = bm.load_models(parsed_files=files,scene_model_ids={'CMU3DEmpty'+p for p in MOHAWK_MODULES})
    library = bm.load_models(parsed_files=files,scene_model_ids={'CMU3DMapLifeSupportVent',*[m['id'] for m in modules]})
    proto = {m['sourcePrototypes'][0]:m for m in modules}
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    image = np.asarray(Sources().frame(RSI, STATE)).reshape(-1,4)
    xy = np.array([((x-15.5)/32,(y-15.5)/32) for y in range(32) for x in range(32)])
    counts = Counter()
    ledger = []
    for path in sorted((bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Dropships/Mohawk').glob('*.yml')):
        header, records = scene.read_map(path,catalog['mapPrototypeMigrations'])
        slots = {uid:r for uid,r in records.items() if r['prototype'] in MOHAWK_MODULES}
        if not slots:
            continue
        defaults = {r['prototype']:inventory.component_map(resolver.resolve(r['prototype'])) for r in records.values() if r['prototype']}
        data = scene.build_scene(header,records,catalog,library,defaults)
        data['tiles'] = []
        data['map']['path'] = path.relative_to(bm.ROOT).as_posix()
        data['instances'] = [e for e in data['instances'] if e.get('modelId')]
        grilles = {e['sharedUtilityGrille']:e['id'] for e in data['instances'] if 'sharedUtilityGrille' in e}
        for whole in (False,True):
            raw,_ = export_region(data,library,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            file = out/(path.stem+('-whole' if whole else '-region')+'.glb')
            file.write_bytes(raw)
            roots,trace = placed_meshes(file)
            for uid,record in slots.items():
                owner = record['prototype']
                node = roots[uid]
                assert node['extras']['utilityMountPose']=='empty' and node['extras']['matchKind']=='exact'
                assert np.allclose(node.get('rotation',[0,0,0,1]),[0,0,0,1])
                _,paint = trace(node,xy,highest=True)
                mask = image[:,3]>0
                assert np.array_equal(paint[:,3],image[:,3]) and np.array_equal(paint[mask],image[mask])
                if uid in grilles:
                    vent = roots[grilles[uid]]
                    assert 'mesh' not in vent and not vent.get('children') and vent['extras']['sharedUtilityGrille']==uid
                    assert vent['translation']==node['translation']
                saved = dict(record['components'],ContainerContainer={'containers':{SLOT:{'ent':42}}})
                assert rejection({'prototype':owner,'matchKind':'exact'},proto[owner],defaults[owner],saved)
                if not whole:
                    counts[owner]+=1
                    ledger.append(dict(path=data['map']['path'],uid=uid,prototype=owner,sharedVent=grilles.get(uid)))
            if grilles:
                # A filtered export may ask for only the vent at the shared center.
                vents=set(grilles.values())
                isolated={**data,'instances':[e for e in data['instances'] if e['id'] in vents]}
                clipped,_=export_region(isolated,library,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
                check=out/(path.stem+('-whole' if whole else '-region')+'-vent-only.glb')
                check.write_bytes(clipped)
                isolated_roots,isolated_trace=placed_meshes(check)
                for uid in vents:
                    root=isolated_roots[uid]
                    assert 'sharedUtilityGrille' not in root['extras']
                    _,paint=isolated_trace(root,xy,highest=True)
                    assert np.array_equal(paint[mask],image[mask])
    assert sorted(counts.values())==[4,8,8] and sum(r['sharedVent'] is not None for r in ledger)==4
    assets = {m['id']+'.glb':bm.glb_bytes(m) for m in modules}
    manifest = json.dumps({k:sha256(v).hexdigest() for k,v in assets.items()},sort_keys=True,indent=2).encode()
    folder = out.parent/('mohawk-utility-bases-'+sha256(manifest).hexdigest()[:12])
    folder.mkdir(exist_ok=True)
    for name,payload in {**assets,'snapshot.json':manifest,'placements.json':json.dumps(ledger,indent=2).encode()}.items():
        dest=folder/name
        if dest.exists():
            assert dest.read_bytes()==payload
        else:
            dest.write_bytes(payload)
    print(folder,counts)


if __name__=='__main__':
    main()
