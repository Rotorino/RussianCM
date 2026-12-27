"""Replay nine saved Hunter trophy cabinets, their wall mounts and all stock animation frames."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import inventory
import scene
from author_architecture_hunter_trophy_racks import PREFIX, RSI
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from hunter_rack_placement import FLOOR


def main(out):
    out.mkdir(exist_ok=True, parents=True)
    racks = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_trophy_racks.yml')
    by_ref = {m['referencePrototype']:m for m in racks}
    art = Sources()
    checks = []
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    for path in sorted((bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip').glob('*.yml')):
        header,records = scene.read_map(path)
        targets = {uid:r for uid,r in records.items() if r['prototype'] in by_ref}
        if not targets:
            continue
        def location(uid):
            xf = records[uid]['components']['Transform']
            return (xf['parent'], *scene.finite_vector(xf['pos']))
        by_cell = {location(uid):uid for uid in targets}
        assert len(by_cell)==len(targets)
        walls = {location(uid):uid for uid,r in records.items() if r['prototype'].startswith(
                'CMUHunterShipWallTurfClosedWallHuntership') and 'pos' in r['components']['Transform']}
        centers = [location(uid) for uid,r in targets.items() if r['prototype']==PREFIX+'CenterSouth']
        hosts = {}
        for grid,x,y in centers:
            for j in (0,1):
                for i in (-1,0,1):
                    target = by_cell[grid,x+i,y+j]
                    hosts[target] = walls[grid,x+i,y+1]
        assert hosts.keys()==targets.keys()
        host_types = {records[u]['prototype'] for u in hosts.values()}
        floor_by_cell={location(u):u for u,r in records.items() if r['prototype']==FLOOR}
        floor_under={u:floor_by_cell[location(u)] for u in targets if location(u) in floor_by_cell}
        host_types.add(FLOOR)
        files = list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_walls.yml'))
        files += list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_deck.yml'))
        ids = {m['id'] for _,rows in files for m in rows if host_types.intersection(m.get('sourcePrototypes',[]))}
        models = racks + bm.load_models(parsed_files=files,scene_model_ids=ids)
        defaults = {r:inventory.component_map(resolver.resolve(r)) for r in by_ref.keys()|host_types}
        active = set(hosts)|set(hosts.values())|set(floor_under.values())
        # Preserve straight/connected wall context around the actual mounting tiles.
        records = {u:r for u,r in records.items() if u in active or r['prototype'] in host_types or
                   'Map' in r['components'] or 'MapGrid' in r['components']}
        data = scene.build_scene(header,records,catalog,models,defaults)
        data['map']['path'] = path.relative_to(bm.ROOT).as_posix()
        data['instances'] = [e for e in data['instances'] if e['id'] in active]
        data['tiles'] = []
        for mode in ('region','whole'):
            raw,_ = export_region(data,models,[0,0,0],100000,False,False,all_levels=True,whole_scene=mode=='whole')
            file = out/(path.stem+'-'+mode+'.glb')
            file.write_bytes(raw)
            roots,trace = placed_meshes(file)
            assert set(roots)==active
            for uid,r in targets.items():
                model = by_ref[r['prototype']]
                node = roots[uid]
                top = 'Top' in model['id']
                _,x,y = location(uid)
                assert np.allclose(node['translation'],(x,0,-y+int(top)))
                assert node['extras']['matchKind']=='exact'
                fitted = node['extras']['modelId'].endswith('RaisedDeck')
                expect_fit = uid in floor_under and ('BottomLeft' in model['id'] or 'BottomRight' in model['id'])
                assert fitted==expect_fit,(path,uid,node['extras'])
                floor_samples=0
                if fitted:
                    xx,yy=np.meshgrid((np.arange(32)-15.5)/32,(np.arange(32)-15.5)/32)
                    grid=np.c_[xx.ravel(),yy.ravel()]
                    low,_=trace(node,grid,lowest=True)
                    surface,_=trace(roots[floor_under[uid]],grid,highest=True)
                    valid=np.isfinite(low)&np.isfinite(surface)
                    assert np.all(low[valid]>=surface[valid]-1e-6)
                    floor_samples=int(np.isclose(low[valid],surface[valid],atol=1e-6).sum())
                    assert floor_samples>0
                points = sample_points(top,fitted)
                source = art.frame(RSI,model['referenceState'],0)
                n = check_face(node,trace,points,source)
                wall = roots[hosts[uid]]
                # On the GLB Z axis, the mounting plane is -0.5 behind the cabinet.
                # Measure against the hull at every painted source pixel.
                mask = np.array(source).reshape(-1,4)[:,3]>0
                coords = points[mask]
                delta = np.array(wall['translation'])-node['translation']
                z,_ = trace(wall,coords-delta[:2],front=True,highest=True)
                face = z+delta[2]
                contacts = np.isclose(face,-.5,atol=1e-5)
                assert np.max(face)<=-.5+1e-5,(path,uid,np.unique(face))
                checks.append(dict(path=data['map']['path'],uid=uid,wall=hosts[uid],mode=mode,pixels=n,raisedDeck=fitted,deckContactSamples=floor_samples,
                                   contactSamples=int(contacts.sum()),openBackingSamples=int((~np.isfinite(face)).sum()),
                                   recessedBackingSamples=int((np.isfinite(face)&~contacts).sum())))
            for grid,x,y in centers:
                assembly = {by_cell[grid,x+i,y+j] for i in (-1,0,1) for j in (0,1)}
                mounted = [row for row in checks if row['path']==data['map']['path'] and row['mode']==mode
                           and row['uid'] in assembly and row['contactSamples']>0]
                assert mounted,(path,x,y)
                # The three lower bays stand on the floor and support the top row.
                # Sample the common height on both sides of each horizontal join.
                seam = np.column_stack((np.arange(-15.5,16)/32,np.ones(32)))
                for i in (-1,0,1):
                    for j in (0,1):
                        node = roots[by_cell[grid,x+i,y+j]]
                        points = seam + [0,(j-.5)/32]
                        face,paint = trace(node,points,front=True,highest=True)
                        assert np.all(paint[:,3]>0) and np.all(face>-.5),(path,x+i,y+j)
    assert Counter(r['mode'] for r in checks)=={'whole':54,'region':54}
    assets = {}
    for model in racks:
        state = model['referenceState']
        file = out/(model['id']+'.glb')
        raw = bm.glb_bytes(model)
        file.write_bytes(raw)
        assets[file.name] = sha256(raw).hexdigest()
        elapsed = 0
        for i,delay in enumerate(model['spriteStates'][state]['delays']):
            roots,trace = placed_meshes(file,standalone=True,animation=state,seconds=elapsed+delay/2)
            check_face(roots[None],trace,sample_points('Top' in model['id'],model['id'].endswith('RaisedDeck')),art.frame(RSI,state,0,i))
            elapsed += delay
    (out/'review.json').write_text(json.dumps(checks,indent=2)+'\n')
    (out/'snapshot.json').write_text(json.dumps(assets,indent=2)+'\n')
    print('9 cabinets, 54 wall-mounted sections, 30 animated source frames, 2 placed export modes')


def sample_points(upper,fitted=False):
    points = np.array([((x-15.5)/32,1+int(upper)-(y+.5)/32) for y in range(32) for x in range(32)])
    if fitted:
        toe=points[:,1]<2/32
        points[toe,1]=.049+points[toe,1]*(1-.049*16)
    return points


def check_face(node,trace,points,source):
    _,paint = trace(node,points,front=True,highest=True)
    expected = np.array(source).reshape(-1,4)
    mask = expected[:,3]>0
    assert np.array_equal(expected[:,3],paint[:,3]) and np.array_equal(expected[mask],paint[mask])
    return int(mask.sum())


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
