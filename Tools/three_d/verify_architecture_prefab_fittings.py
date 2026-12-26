"""Check all stock accessory frames and the physical seat of every mapped roof fitting."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import build_models as bm
import inventory
import scene
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_printed_mounts import read_mount_cells


def face(model,frame,root,trace,art):
    state = model['referenceState']
    image = art.frame(model['referenceRsi'],state,frame=frame)
    module = state.startswith(('vent','solarpanel'))
    bottom = image.getbbox()[3]
    xy = np.array([((x-15.5)/32,(y-15.5)/32 if module else (bottom-y-.5)/32)
                   for y in range(32) for x in range(32)])
    _,paint = trace(root,xy,front=not module,highest=True)
    source = np.array(image).reshape(-1,4)
    visible = source[:,3]>0
    assert np.array_equal(source[:,3],paint[:,3]) and np.array_equal(source[visible],paint[visible]),(model['id'],frame)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('neighbors',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_prefab_fittings.yml')
    art = Sources()
    with TemporaryDirectory() as temp:
        f = Path(temp)/'frame.glb'
        for model in models:
            state = model['referenceState']
            for i,frame in enumerate(model['spriteStates'][state]['frames']):
                pose = {**model,'parts':frame['parts']}
                pose.pop('spriteStates')
                f.write_bytes(bm.glb_bytes(pose))
                roots,trace = placed_meshes(f,standalone=True)
                face(model,i,roots[None],trace,art)
    inv = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    files = list(bm.model_files(bm.WORLD_SOURCE))
    definitions = {d['id']:d for _,defs in files for d in defs if d['type']=='cmu3DModel'}
    bindings = {p:k for k,m in definitions.items() for p in m.get('sourcePrototypes',[])}
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    ledger = json.loads(args.neighbors.read_bytes())
    rows = []
    for name in sorted({r['path'] for r in ledger}):
        group = [r for r in ledger if r['path']==name]
        wanted = {r['uid'] for r in group}
        header,records = read_mount_cells(bm.ROOT/name,group,inv)
        refs = {r['prototype'] for r in records.values() if r['prototype']}
        ids = {bindings[p] for p in refs if p in bindings}
        ids.update(d for i in list(ids) for d in definitions[i].get('directionalModels',[]) if d)
        lib = bm.load_models(parsed_files=files,scene_model_ids=ids)
        by_id = {m['id']:m for m in lib}
        defaults = {p:inventory.component_map(resolver.resolve(p)) for p in refs}
        for uid,r in records.items():
            if grid:=r['components'].get('MapGrid'):
                pts = [e['pos'] for e in group if e['grid']==uid]
                grid['chunks'] = {k:c for k,c in grid['chunks'].items() if any(
                    tuple(math.floor(v/c.get('size',16)) for v in pt)==scene.finite_vector(c['ind']) for pt in pts)}
        sc = scene.build_scene(header,records,{**inv,'prototypes':[p for p in inv['prototypes'] if p['id'] in refs]},lib,defaults)
        sc['map']['path'] = name
        sc['tiles'] = []
        entries = {e['id']:e for e in sc['instances']}
        supports = {entries[uid].get('prefabFittingSupport') for uid in wanted}-{None}
        sc['instances'] = [e for e in sc['instances'] if e['id'] in wanted|supports]
        for whole in (False,True):
            raw,_ = export_region(sc,lib,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            f = args.output/(Path(name).stem+('-whole.glb' if whole else '-region.glb'))
            f.write_bytes(raw)
            roots,trace = placed_meshes(f)
            assert roots.keys()==wanted|supports,(name,sorted((wanted|supports)-roots.keys()))
            for uid in sorted(wanted):
                e = entries[uid]
                m = by_id[e['modelId']]
                assert e['matchKind']=='exact' and e['renderYaw']==0,(name,uid,e)
                root = roots[uid]
                face(m,0,root,trace,art)
                point = np.array(root['translation'])
                x,y,z = e['position']
                seat = e.get('renderOffset',[0,0,0])[2]
                assert np.allclose(point,[x,z+e.get('elevation',0)+seat,-y],atol=1e-5,rtol=0)
                support = e.get('prefabFittingSupport')
                if support is not None:
                    # Probe actual opaque top triangles below the physical footprint. Use the
                    # intersections' top height as an independent check on the scene resolver.
                    surface = roots[support]
                    samples = []
                    for p in m['parts']:
                        if p['label'] not in ('Mounting foot','Module housing'):
                            continue
                        lo,hi = bm.vector(p['min']),bm.vector(p['max'])
                        for u in np.linspace(lo[0]+.00001,hi[0]-.00001,5):
                            for v in np.linspace(lo[1]+.00001,hi[1]-.00001,5):
                                samples.append([point[0]+u-surface['translation'][0],point[2]-v-surface['translation'][2]])
                    heights,_ = trace(surface,np.asarray(samples),highest=True)
                    actual = np.max(heights)+surface['translation'][1]
                    assert abs(actual-point[1])<1e-5,(name,uid,e['prototype'],support,actual,point[1])
                if not whole:
                    rows.append(dict(map=name,uid=uid,prototype=e['prototype'],position=e['position'],
                                     support=support,supportPrototype=entries[support]['prototype'] if support else None,
                                     height=float(point[1]),seat=seat))
        print(Path(name).name,len(group),'fittings',len(supports),'distinct supports',flush=True)
    assert len(rows)==146
    (args.output/'placements.json').write_text(json.dumps(rows,indent=2))
    assets = {m['id']+'.glb':bm.glb_bytes(m) for m in models}
    manifest = json.dumps({k:sha256(v).hexdigest() for k,v in assets.items()},sort_keys=True,indent=2).encode()
    snapshot = args.output.parent/('prefab-fittings-'+sha256(manifest).hexdigest()[:12])
    snapshot.mkdir(exist_ok=True)
    for name,raw in {**assets,'snapshot.json':manifest}.items():
        dest = snapshot/name
        if dest.exists():
            assert dest.read_bytes()==raw
        else:
            dest.write_bytes(raw)
    print(snapshot,Counter(r['prototype'] for r in rows))


if __name__=='__main__':
    main()
