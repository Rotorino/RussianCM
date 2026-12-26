"""Measure the reduced camera brackets at the forty saved pivots in both export modes."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np

import build_models as bm
import inventory
import scene
from author_map_surveillance_camera import RSI
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_printed_mounts import read_mount_cells


def overlap(a,b):
    # Separating axes for two upright, yawed boxes. Require actual material overlap.
    def box(part):
        lo,hi = (np.array(bm.vector(part[key])) for key in ('min','max'))
        angle = math.radians(part.get('yaw',0))
        c,s = math.cos(angle),math.sin(angle)
        return (hi+lo)/2,(hi-lo)/2,np.array([[c,s],[-s,c]])
    ac,ah,axes = box(a)
    bc,bh,other = box(b)
    if abs(ac[2]-bc[2])>=ah[2]+bh[2]-1e-7:
        return False
    for axis in np.vstack((axes,other)):
        span = ah[:2] @ abs(axes @ axis) + bh[:2] @ abs(other @ axis)
        if abs((ac[:2]-bc[:2]) @ axis)>=span-1e-7:
            return False
    return True


def check_camera_poses(cameras):
    count = 0
    for camera in cameras:
        for state in camera['spriteStates'].values():
            for frame in state['frames']:
                parts = frame['parts']
                mount,arm,spindle = (next(p for p in parts if p['label']==name)
                                     for name in ('Mount plate','Support arm','Pan spindle'))
                head = [p for p in parts if p['label'] in ('Housing flange','Lens hood','Upper shell')]
                assert overlap(mount,arm) and overlap(arm,spindle) and any(overlap(spindle,p) for p in head),camera['id']
                count += 1
    assert count==56,count
    return count


def check_mount(node,hosts,geometry,trace):
    parts = {p['label']:p for p in geometry}
    plate,spindle = (parts[k] for k in ('Mount plate','Pan spindle'))
    def center(part):
        x,y,z = (np.array(part['min'])+part['max'])/2
        return np.array([x,z,-y])
    mid = center(plate)
    delta = mid-center(spindle)
    axis = 0 if abs(delta[0])>abs(delta[2]) else 2
    sign = np.sign(delta[axis])
    height = plate['max'][2]-plate['min'][2]
    width = plate['max'][0]-plate['min'][0]
    along = 2 if axis==0 else 0
    axes = [along,1]
    points = np.array([(mid[along]+u*width,mid[1]+v*height) for v in np.linspace(-.42,.42,9)
                       for u in np.linspace(-.42,.42,9)])
    orientation = dict(side=axis==0,front=axis==2)
    screen = np.array([-1,1] if axis==0 else [1,1])
    bracket,_ = trace(node,points*screen,**orientation,highest=sign>0,lowest=sign<0,underside=sign<0)
    assert np.all(np.isfinite(bracket))
    gaps = []
    for host in hosts:
        offset = np.array(host['translation'])-node['translation']
        wall,_ = trace(host,(points-offset[axes])*screen,**orientation,highest=sign<0,lowest=sign>0,underside=sign>0)
        gaps.append(abs(bracket-wall-offset[axis]))
    assert np.all(np.min(gaps,axis=0)<1e-5),(node['name'],np.unique(np.min(gaps,axis=0)))
    return len(points)


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    prior = json.loads((bm.ROOT/'Tools/three_d/generated/mohawk-camera-mount-review.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    cameras = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_mohawk_cameras.yml')
    check_camera_poses(cameras)
    by_id = {m['id']:m for m in cameras}
    hull_files = list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_ship_hulls.yml'))
    art = Sources()
    points = np.array([((x-15.5)/32,(y-15.5)/32) for y in range(32) for x in range(32)])
    proof = []
    for path in sorted({r['map'] for r in prior['placements']}):
        rows = [r for r in prior['placements'] if r['map']==path]
        ledger = [dict(uid=r['uid'],neighbors=[(None,u) for u in r['hosts']]) for r in rows]
        h,records = read_mount_cells(bm.ROOT/path,ledger,catalog)
        targets = {r['uid'] for r in rows}
        hosts = {u for r in rows for u in r['hosts']}
        host_refs = {records[u]['prototype'] for u in hosts}
        ids = {m['id'] for _,entries in hull_files for m in entries if host_refs.intersection(m.get('sourcePrototypes',[]))}
        models = cameras+bm.load_models(parsed_files=hull_files,scene_model_ids=ids)
        defs = {r['prototype']:inventory.component_map(resolver.resolve(r['prototype'])) for r in records.values() if r['prototype']}
        data = scene.build_scene(h,records,catalog,models,defs)
        data['instances'] = [e for e in data['instances'] if e['id'] in targets|hosts]
        data['tiles'] = []
        data['map']['path'] = path
        for mode in ('region','whole'):
            raw,_ = export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
            f = out/(Path(path).stem+'-'+mode+'.glb')
            f.write_bytes(raw)
            roots,trace = placed_meshes(f)
            for row in rows:
                n = roots[row['uid']]
                m = by_id[n['extras']['modelId']]
                assert np.allclose(n.get('rotation',[0,0,0,1]),[0,0,0,1],atol=1e-6)
                _,rgba = trace(n,points,highest=True)
                src = np.array(art.frame(RSI,'camera',m['referenceDirection'])).reshape(-1,4)
                mask = src[:,3]>0
                assert np.array_equal(rgba[mask],src[mask])
                added = int((~mask&(rgba[:,3]>0)).sum())
                assert added<=row['extraVisibleSamples']
                entry = next(e for e in data['instances'] if e['id']==row['uid'])
                geometry = data.get('geometryVariants',{}).get(entry.get('geometryKey'),m['parts'])
                contacts = check_mount(n,[roots[u] for u in row['hosts']],geometry,trace)
                proof.append(dict(map=path,uid=row['uid'],mode=mode,painted=int(mask.sum()),
                                  previous=row['extraVisibleSamples'],extra=added,contacts=contacts))
    assert len(proof)==80
    assets = {}
    for model in cameras:
        data = bm.glb_bytes(model)
        file = out/(model['id']+'.glb')
        file.write_bytes(data)
        assets[file.name] = sha256(data).hexdigest()
    (out/'review.json').write_text(json.dumps(proof,indent=2)+'\n')
    (out/'snapshot.json').write_text(json.dumps(assets,indent=2)+'\n')
    print({k:sum(r[k] for r in proof if r['mode']=='region') for k in ('painted','previous','extra','contacts')})


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
