"""Build private orbital workstation fit candidates beside the six actual saved chairs.

The study keeps fixture-owned console bindings out of the shared library.
The anti-air console is sampled in both power appearances. Its live power adapter remains fixture work.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from shutil import copy2, copytree

import numpy as np
from PIL import Image
import yaml

import build_models as bm
import inventory
import scene
import surfaces
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_orbital_assembly import ANTI_AIR, CHAIR, LOADER, OWNERS, saved_members
from verify_architecture_printed_mounts import read_mount_cells

RSI = '_RMC14/Structures/Machines/computer.rsi'


def console(owner,state,image,texture_dir,skins):
    parts,supports = [],[]
    # Lower four source rows form the seat plinth, whose top meets the chair's stock baseline.
    # The control strip projects from the left of the rear panel. Its inner bezel is set back
    # far enough to clear the chair's projecting arm. All fore/aft depths are inferred.
    regions = [('foot deck',(0,28,32,32),-.30),('outer control bank',(0,0,9,28),-.04),
               ('inner bezel',(9,0,11,28),.27),('rear enclosure',(11,0,32,28),.31)]
    for label,(x,y,r,b),front in regions:
        for l,t,right,bottom,crop in opaque_rects(image.crop((x,y,r,b))):
            key = 'CMU3DOrbitalFitArt'+sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:20]
            if key not in skins:
                crop.save(texture_dir/(key+'.png'))
                skins[key] = dict(type='cmu3DSurface',id=key,atlasIndex=55000+len(skins),
                                  texture='/Textures/OrbitalFit/'+key+'.png')
            part_name = f'{label} {l}.{t}'
            parts.append(box(part_name,((x+l-16)/32,front,(32-y-bottom)/32),
                             ((x+right-16)/32,.46,(32-y-t)/32),'#FFFFFF',surface=key,surfaceAxis='XZ'))
            if label=='foot deck' and t==0:
                supports.append(part_name)
    assert supports
    return dict(type='cmu3DModel',id='CMU3DOrbitalFit'+('AntiAir' if owner==ANTI_AIR else 'Loader')+state.replace('_',''),
                label='Orbital console fit study',status='draft',sourcePrototypes=[owner],referencePrototype=owner,
                referenceRsi=RSI,referenceState=state,parts=parts,supportSurfaces=supports,
                description='Source-painted control bank and rear enclosure above a 0.125-tile seat plinth. Depths are inferred.')


def main(out):
    out.mkdir(parents=True,exist_ok=True)
    local = out/'study'
    resources = local/'Content.CMU/Resources'
    world = resources/'ThreeD/Prototypes/World'
    world.mkdir(parents=True,exist_ok=True)
    textures = resources/'Textures/OrbitalFit'
    textures.mkdir(parents=True,exist_ok=True)
    chair_file = 'colony_architecture_orbital_seat.yml'
    copy2(bm.WORLD_SOURCE/chair_file,world/chair_file)
    copytree(bm.ROOT/'Content.CMU/Resources/Textures/CMU14/ThreeD/OrbitalSeat',
             resources/'Textures/CMU14/ThreeD/OrbitalSeat',dirs_exist_ok=True)
    art = Sources()
    skins = {}
    variants = {}
    for owner,states in ((LOADER,['ob_console']),(ANTI_AIR,['ob_console','ob_console0'])):
        off = art.frame(RSI,'ob_console0')
        for state in states:
            im = art.frame(RSI,state)
            if owner==ANTI_AIR:
                im = Image.alpha_composite(off,im)
            variants[owner,state] = console(owner,state,im,textures,skins)
    (textures/'LICENSE.txt').write_text(f"{RSI}: {art.metadata[RSI]['license']}. {art.metadata[RSI]['copyright']}\n",encoding='utf-8')
    (world/'console_surfaces.yml').write_text(yaml.safe_dump(list(skins.values()),sort_keys=False),encoding='utf-8')
    (local/'console-options.yml').write_text(yaml.safe_dump(list(variants.values()),sort_keys=False),encoding='utf-8')
    surfaces.ROOT,surfaces.SOURCE = local,world
    surfaces.load_surfaces.cache_clear()
    chairs = bm.load_models(world/chair_file)
    assert all(m['placement']=='surface' for m in chairs)
    cat = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defs = {owner:inventory.component_map(resolver.resolve(owner)) for owner in OWNERS}
    px,py = np.meshgrid(np.arange(32),np.arange(32))
    points = np.column_stack(((px.ravel()-15.5)/32,(31.5-py.ravel())/32))
    checks = []
    for name in sorted({m['path'] for m in cat['maps'] if CHAIR in m['prototypeCounts']}):
        path = bm.ROOT/name
        rows = saved_members(path)
        h,rec = read_mount_cells(path,rows,cat)
        ids = {r['uid'] for r in rows}
        owner, = {rec[u]['prototype'] for u in ids if rec[u]['prototype']!=CHAIR}
        for (proto,state),candidate in variants.items():
            if proto!=owner:
                continue
            desk = bm.validate_model(candidate)
            models = chairs+[desk]
            data = scene.build_scene(h,rec,cat,models,defs)
            data['instances'] = [e for e in data['instances'] if e['id'] in ids]
            data['tiles'] = []
            data['map']['path'] = name
            for mode in ('region','whole'):
                raw,_ = export_region(data,models,[0,0,0],100000,False,False,all_levels=True,whole_scene=mode=='whole')
                file = out/f'{path.stem}-{state}-{mode}.glb'
                file.write_bytes(raw)
                roots,trace = placed_meshes(file)
                assert set(roots)==ids
                for u in ids:
                    if rec[u]['prototype']!=CHAIR:
                        continue
                    n = roots[u]
                    other, = [v for v in ids if rec[v]['prototype']==owner and
                              rec[v]['components']['Transform']['pos']==rec[u]['components']['Transform']['pos']]
                    host = roots[other]
                    lift = n['translation'][1]-host['translation'][1]
                    assert np.allclose(np.array(n['translation'])-host['translation'],[0,.127,0])
                    m = next(m for m in chairs if m['id']==n['extras']['modelId'])
                    assert n['extras']['matchKind']==host['extras']['matchKind']=='exact'
                    chair = art.frame(m['referenceRsi'],'ob_chair',m['referenceDirection'])
                    background = art.frame(RSI,state)
                    if owner==ANTI_AIR:
                        background = Image.alpha_composite(art.frame(RSI,'ob_console0'),background)
                    depth,seat = trace(n,points-[0,lift],front=True,highest=True)
                    rear,screen = trace(host,points,front=True,highest=True)
                    visible = depth>rear
                    actual = np.where(visible[:,None],seat,screen)
                    expected = np.array(Image.alpha_composite(background,chair)).reshape(-1,4)
                    mask = expected[:,3]>0
                    assert np.array_equal(actual[:,3],expected[:,3]) and np.array_equal(actual[mask],expected[mask])
                    # Independently compare the solid boxes for physical intersections at this pose.
                    chair_bounds = np.array([[p['min'],p['max']] for p in m['parts']])+[0,0,lift]
                    cabinet = np.array([[p['min'],p['max']] for p in desk['parts']])
                    overlap = np.minimum(chair_bounds[:,None,1],cabinet[:,1])-np.maximum(chair_bounds[:,None,0],cabinet[:,0])
                    assert not np.any(np.all(overlap>1e-7,axis=-1)), (u,other,np.max(overlap.min(axis=-1)))
                    contacts = (overlap[:,:,0]>0)&(overlap[:,:,1]>0)&np.isclose(chair_bounds[:,None,0,2]-cabinet[:,1,2],.002)
                    assert contacts.any()
                    checks.append(dict(map=name,chair=u,console=other,state=state,mode=mode,
                                       projectedSourcePixels=int(mask.sum()),supportedFootPairs=int(contacts.sum()),
                                       surfaceClearance=round(lift-.125,6)))
    assert len(checks)==14
    (out/'assembly-review.json').write_text(json.dumps(checks,indent=2)+'\n')
    assets = {}
    for model in chairs+[bm.validate_model(row) for row in variants.values()]:
        raw = bm.glb_bytes(model)
        name = model['id']+'.glb'
        (out/name).write_bytes(raw)
        assets[name] = sha256(raw).hexdigest()
    (out/'snapshot.json').write_text(json.dumps(assets,indent=2)+'\n')
    print(len(checks),'joint appearance and clearance checks')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
