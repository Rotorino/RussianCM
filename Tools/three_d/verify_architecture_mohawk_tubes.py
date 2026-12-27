"""Replay directional Mohawk socket art and saved cabin light placements."""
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
from author_architecture_mohawk_tubes import RSI as TUBES
from author_map_surveillance_camera import RSI as CAMERAS, MODEL as CAMERA_MODEL
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes


def compare(root, trace, image, camera=False):
    points = np.array([((x-15.5)/32,(y-15.5)/32) for y in range(32) for x in range(32)])
    _, rgba = trace(root,points,highest=True)
    source = np.array(image).reshape(-1,4)
    if not camera:
        assert np.array_equal(rgba[:,3],source[:,3])
    assert np.array_equal(rgba[source[:,3]>0],source[source[:,3]>0])


def main(out, cameras):
    out.mkdir(parents=True,exist_ok=True)
    family = 'cameras' if cameras else 'tubes'
    rsi = CAMERAS if cameras else TUBES
    files = list(bm.model_files(bm.WORLD_SOURCE/f'colony_architecture_mohawk_{family}.yml'))
    models = bm.load_models(parsed_files=files)
    raw = [r for _,docs in files for r in docs if r['type']=='cmu3DModel']
    ids = {m['id']:m for m in models}
    src = {p for m in models for p in m['sourcePrototypes']}
    art = Sources()
    hashes = {}
    original = {m['id']:m for m in bm.load_models(CAMERA_MODEL)} if cameras else {}
    for m in models:
        path = out/(m['id']+'.glb')
        data = bm.glb_bytes(m)
        path.write_bytes(data)
        hashes[path.name] = sha256(data).hexdigest()
        size, = struct.unpack_from('<I',data,12)
        doc = json.loads(data[20:20+size])
        _,trace = placed_meshes(path,standalone=True)
        if cameras:
            key = m['id'].replace('MohawkHalf','').replace('MohawkFull','')
            assert m['spriteStates']==original[key]['spriteStates']
            baseline = bm.glb_bytes(original[key])
            baseline_size, = struct.unpack_from('<I',baseline,12)
            expected = json.loads(baseline[20:20+baseline_size])
            assert data[28+size:]==baseline[28+baseline_size:]
            for field in ('animations','accessors','meshes','materials','nodes','textures'):
                assert doc.get(field)==expected.get(field),(key,field)
        for state,num in doc['extras'].get('spriteStaticScenes',{}).items():
            root = {'children':doc['scenes'][num]['nodes']}
            compare(root,trace,art.frame(rsi,state,m['referenceDirection']),cameras)
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults = {p:inventory.component_map(resolver.resolve(p)) for p in src}
    ledger = []
    for name,entry in {r['path']:r for r in catalog['maps']}.items():
        if not src.intersection(entry['prototypeCounts']):
            continue
        header,records = scene.read_map(bm.ROOT/name,catalog['mapPrototypeMigrations'])
        sc = scene.build_scene(header,records,catalog,raw,defaults)
        sc['map']['path'] = name
        sc['tiles'] = []
        sc['instances'] = [e for e in sc['instances'] if e['prototype'] in src]
        assert len(sc['instances'])==sum(entry['prototypeCounts'].get(p,0) for p in src)
        for whole in (False,True):
            blob,_ = export_region(sc,models,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            path = out/(Path(name).stem+('-whole' if whole else '-region')+'.glb')
            path.write_bytes(blob)
            roots,trace = placed_meshes(path)
            for e in sc['instances']:
                uid,p = e['id'],e['prototype']
                assert uid in roots,(name,uid,p,e.get('unsupportedState'))
                root = roots[uid]
                m = ids[e['modelId']]
                components = records[uid]['components']
                xf = {**defaults[p]['Transform'],**components['Transform']}
                yaw = scene.radians(xf.get('rot',0))
                x,y = scene.finite_vector(xf['pos'])
                dx,dy = scene.finite_vector(defaults[p]['Sprite']['offset'])
                if cameras:
                    dx,dy = 0,.1  # Swivel plate is 0.4 behind the pivot.
                else:
                    dy = 0  # Double-tube mounting edge touches the cabin face.
                expected = (x+dx*math.cos(yaw)-dy*math.sin(yaw),e.get('elevation',0),
                            -(y+dx*math.sin(yaw)+dy*math.cos(yaw)))
                assert math.dist(root['translation'],expected)<1e-5,(name,uid,expected,root['translation'])
                direction = (0,2,1,3)[round(yaw/(math.pi/2))%4]
                assert m['referenceDirection']==direction
                state = defaults[p]['Sprite']['layers'][0]['state']
                compare(root,trace,art.frame(rsi,state,direction),cameras)
                if not whole:
                    ledger.append(dict(path=name,uid=uid,prototype=p,direction=direction,state=state))
    assert len(ledger)==(40 if cameras else 68)
    (out/'placements.json').write_text(json.dumps(ledger,indent=2))
    manifest = json.dumps(hashes,sort_keys=True,indent=2).encode()
    snapshot = out.parent/(f'mohawk-{family}-'+sha256(manifest).hexdigest()[:12])
    snapshot.mkdir(exist_ok=True)
    for name,data in [('snapshot.json',manifest),*((name,(out/name).read_bytes()) for name in hashes)]:
        dest = snapshot/name
        if dest.exists():
            assert data==dest.read_bytes()
        else:
            dest.write_bytes(data)
    print(snapshot,len(ledger),Counter((r['state'],r['direction']) for r in ledger))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--cameras',action='store_true')
    args = parser.parse_args()
    main(args.out,args.cameras)
