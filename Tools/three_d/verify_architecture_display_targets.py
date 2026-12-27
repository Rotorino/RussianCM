"""Replay the literal saved target owners, migrated names, facings and cutout holes."""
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
from display_target_placement import SUPPORTS
from planet_placed_glb_check import placed_meshes
from verify_architecture_printed_mounts import read_mount_cells


def check_face(model, root, trace, art):
    image = art.frame(model['referenceRsi'],model['referenceState'])
    bottom = image.getbbox()[3]
    xy = np.array([((x-15.5)/32,(bottom-y-.5)/20) for y in range(32) for x in range(32)])
    _,paint = trace(root,xy,front=True,highest=True)
    expected = np.asarray(image).reshape(-1,4)
    visible = expected[:,3]>0
    assert np.array_equal(expected[:,3],paint[:,3]) and np.array_equal(expected[visible],paint[visible]),model['id']
    return int(visible.sum())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('neighbors',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_display_targets.yml')
    by_proto = {p:m for m in models for p in m['sourcePrototypes']}
    files = [item for name in ('colony_architecture_display_targets','garrison_models','garrison_utilities',
             'planet_patterned_carpets','colony_architecture_hunter_deck')
             for item in bm.model_files(bm.WORLD_SOURCE/(name+'.yml'))]
    ids = {d['id'] for _,rows in files for d in rows if set(d.get('sourcePrototypes',[])) & (SUPPORTS | set(by_proto))}
    library = bm.load_models(parsed_files=files,scene_model_ids=ids)
    source_models = [d for _,rows in files for d in rows if d.get('id') in ids]
    ledger = json.loads(args.neighbors.read_bytes())
    inv = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    sprites = {p['id']:p['sprite'] for p in inv['prototypes']}
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    migrations = inv['mapPrototypeMigrations']
    art = Sources()
    counts, rows = Counter(), []
    for name in sorted({r['path'] for r in ledger}):
        group = [r for r in ledger if r['path']==name]
        wanted = {r['uid']:r for r in group}
        header,records = read_mount_cells(bm.ROOT/name,group,inv)
        refs = {r['prototype'] for r in records.values() if r['prototype']}
        defaults = {p:inventory.component_map(resolver.resolve(p)) for p in refs}
        for uid,r in records.items():
            if grid:=r['components'].get('MapGrid'):
                pts = [e['pos'] for e in group if e['grid']==uid]
                grid['chunks'] = {k:c for k,c in grid['chunks'].items() if any(
                    tuple(math.floor(v/c.get('size',16)) for v in pt)==scene.finite_vector(c['ind']) for pt in pts)}
        sc = scene.build_scene(header,records,{**inv,'prototypes':[p for p in inv['prototypes'] if p['id'] in refs]},source_models,defaults)
        sc['map']['path'] = name
        sc['tiles'] = []
        sc['instances'] = [e for e in sc['instances'] if e['id'] in wanted or e['prototype'] in SUPPORTS]
        assert {e['id'] for e in sc['instances']}>=wanted.keys(),name
        for whole in (False,True):
            raw,_ = export_region(sc,library,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            f = args.output/(Path(name).stem+('-whole.glb' if whole else '-region.glb'))
            f.write_bytes(raw)
            roots,trace = placed_meshes(f)
            assert roots.keys()>=wanted.keys(),(name,wanted.keys()-roots.keys())
            for e in sc['instances']:
                if e['id'] not in wanted:
                    continue
                row = wanted[e['id']]
                proto = migrations.get(row['prototype'],row['prototype'])
                assert e['matchKind']=='exact' and e['prototype']==proto and abs(e['renderYaw'])<1e-6
                root = roots[e['id']]
                q = root.get('rotation',[0,0,0,1])
                assert abs(q[1])<1e-6
                x,y,z = e['position']
                dx,dy,dz = e.get('renderOffset',(0,0,0))
                assert math.dist(root['translation'],[x+dx,z+e.get('elevation',0)+dz,-y-dy])<1e-5
                peers = sorted(r['uid'] for r in group if r['prototype']==row['prototype'] and
                               r['pos']==row['pos'] and r['grid']==row['grid'])
                shift = ((len(peers)-1)/2-peers.index(e['id']))*.05
                assert abs(shift-dy)<1e-5
                support = e.get('displayTargetSupport')
                stock_pixels = None
                if support is not None:
                    host = roots[support]
                    delta = np.array(root['translation']) - host['translation']
                    image = art.frame(by_proto[proto]['referenceRsi'],by_proto[proto]['referenceState'])
                    host_id = records[support]['prototype']
                    sp = sprites[host_id]
                    if host_id != 'ConveyorBelt':
                        state = sp.get('state') or sp['layers'][0]['state']
                        source = art.frame(sp['sprite'],state,2 if sp.get('overrideDir')=='East' else 0)
                        if host_id=='RMCCrateBase':
                            source.alpha_composite(art.frame(sp['sprite'],'closed'))
                        stock_pixels = int(np.count_nonzero((np.asarray(image)[:,:,3]>0) & (np.asarray(source)[:,:,3]>0)))
                        expected_pixels = {'RMCTargetArmored':208,'RMCTargetSyndicate':240,'RMCTargetClown':459,
                                           'CMUHunterShipPlacedRMCTargetHumanTargetHSouth':267}
                        assert stock_pixels==expected_pixels[proto]
                    bottom = image.getbbox()[3]-1
                    foot = [col for col in range(32) if image.getpixel((col,bottom))[3]]
                    samples = [[delta[0]+(col-15.5)/32,delta[2]+d] for col in foot for d in (-.019,0,.019)]
                    height,_ = trace(host,np.array(samples),highest=True)
                    assert abs(max(height)-delta[1])<1e-5,(name,e['id'],support,max(height),delta)
                else:
                    assert dz==0,(name,e['id'],dz)
                pixels = check_face(by_proto[proto],root,trace,art)
                if not whole:
                    counts[proto]+=1
                    rows.append(dict(map=name,uid=e['id'],stock=row['prototype'],prototype=proto,
                        stockOverlapPixels=stock_pixels,support=support,height=dz,depthOffset=dy,sourcePosition=row['pos'],savedYaw=row['yaw'],renderYaw=e['renderYaw'],pixels=pixels,
                        coincident=[p[:2] for p in row['neighbors'] if p[2]==p[3]==0]))
    assert sum(counts.values())==117 and len(counts)==7
    assert Counter(round(r['height'],3) for r in rows)=={0:84,.743:22,.054:5,.014:2,.143:4}
    assert {(r['uid'],r['support']) for r in rows if 'corsat.yml' in r['map'] and r['support']} == {
        (uid,9521 if uid%2==0 else 9522) for uid in range(12256,12268)
    } | {(uid,9519 if uid%2==0 else 9520) for uid in range(12274,12284)}
    raw_assets = {m['id']+'.glb':bm.glb_bytes(m) for m in models}
    manifest = json.dumps({k:sha256(v).hexdigest() for k,v in raw_assets.items()},sort_keys=True,indent=2).encode()
    snapshot = args.output.parent/('display-targets-'+sha256(manifest).hexdigest()[:12])
    snapshot.mkdir(exist_ok=True)
    for file,payload in {**raw_assets,'snapshot.json':manifest}.items():
        dest = snapshot/file
        if dest.exists():
            assert dest.read_bytes()==payload
        else:
            dest.write_bytes(payload)
    (args.output/'placements.json').write_text(json.dumps(rows,indent=2))
    print(snapshot,counts)


if __name__=='__main__':
    main()
