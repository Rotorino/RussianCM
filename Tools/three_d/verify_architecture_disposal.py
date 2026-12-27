"""Replay all saved disposal sources, tile gates and both portable GLB modes."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from disposal_pipe_states import SOURCES, source_state
from export_scene import export_region
import inventory
import scene


def verify(output):
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_disposal.yml')
    library = {m['id']:m for m in models}
    models += bm.load_models(bm.WORLD_SOURCE/'garrison_disposal_junctions.yml')
    ids = set(SOURCES)
    source = Sources()
    surfaces = bm.surfaces.load_surfaces()
    payloads, painted = {}, Counter()
    for model in library.values():
        state = model['referenceState']
        image = source.frame(model['referenceRsi'],state)
        projection = Image.new('RGBA',image.size)
        for part in model['parts']:
            if part.get('surface'):
                crop = surfaces[part['surface']]['image']
                projection.paste(crop,(round(16+32*part['min'][0]),round(16-32*part['max'][1])))
        assert projection.getchannel('A').tobytes()==image.getchannel('A').tobytes()
        assert all(a==b for a,b in zip(image.get_flattened_data(),projection.get_flattened_data()) if a[3])
        painted[model['id']] = sum(bool(a) for a in image.getchannel('A').get_flattened_data())
        raw = bm.glb_bytes(model)
        assert raw==bm.glb_bytes(model)
        payloads[model['id']+'.glb'] = raw
    hashes = json.dumps({k:sha256(v).hexdigest() for k,v in payloads.items()},sort_keys=True,indent=2)
    target = output/('disposal-'+sha256(hashes.encode()).hexdigest()[:12])
    target.mkdir(parents=True,exist_ok=True)
    for name,raw in payloads.items():
        if (target/name).exists():
            assert (target/name).read_bytes()==raw
        else:
            (target/name).write_bytes(raw)
    (target/'snapshot.json').write_text(hashes)
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    catalog['prototypes'] = [p for p in catalog['prototypes'] if p['id'] in ids]
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defaults = {ref:inventory.component_map(resolver.resolve(ref)) for ref in ids}
    expected = json.loads((bm.ROOT/'Tools/three_d/generated/hidden-subfloor-census.json').read_bytes())
    totals, rejects, rotations = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    maps = {m['path']:m for m in catalog['maps']}
    for path,entry in sorted(maps.items()):
        present = ids.intersection(entry['prototypeCounts'])
        if not present:
            continue
        header,records = scene.read_map(bm.ROOT/path,catalog.get('mapPrototypeMigrations'))
        uids = {uid for uid,row in records.items() if row['prototype'] in present}
        keep = uids | {uid for uid,row in records.items() if row['components'].keys() & {'Map','MapGrid','ContainerContainer'}}
        for uid in list(keep):
            parent = records[uid]['components'].get('Transform',{}).get('parent')
            while parent in records and parent not in keep:
                keep.add(parent)
                parent = records[parent]['components'].get('Transform',{}).get('parent')
        records = {uid:records[uid] for uid in keep}
        world = scene.build_scene(header,records,catalog,models,defaults)
        world['map']['path'] = path
        world['instances'] = [e for e in world['instances'] if e['id'] in uids]
        hidden = {e['id'] for e in world['diagnostics']['sourceSubfloorHidden']}
        apertures = {e['id'] for e in world['diagnostics']['slabOpenings']['applied']}
        modeled = set()
        for uid in uids:
            proto = records[uid]['prototype']
            totals[proto]['saved'] += 1
            totals[proto]['covered'] += uid in hidden
        for ent in world['instances']:
            uid,proto = ent['id'],ent['prototype']
            if not ent.get('modelId'):
                rejects[proto][ent.get('unsupportedState','unbound')] += 1
                print('fallback',path,uid,ent.get('unsupportedState'),records[uid]['components'].get('Transform'),flush=True)
                continue
            anchored = ent['anchored']
            assert ent['spriteState']==source_state(SOURCES[proto],anchored)
            assert uid not in hidden and (uid in apertures)==anchored
            totals[proto]['installed' if anchored else 'loose'] += 1
            rotations[proto][f"{math.degrees(ent['yaw']) % 360:.4f}"] += 1
            modeled.add(uid)
        assert not (hidden & apertures)
        # Keep the original slab fragments in the GLB for every opened source tile.
        world['tiles'] = [tile for tile in world['tiles'] if tile.get('openingSources')]
        for whole in (False,True):
            raw,_ = export_region(world,models,[0,0,0],100000,False,True,all_levels=True,whole_scene=whole)
            size = struct.unpack_from('<I',raw,12)[0]
            doc = json.loads(raw[20:20+size])
            roots = {n['extras']['savedUid']:n for n in doc['nodes'] if 'savedUid' in n.get('extras',{})}
            assert roots.keys() == modeled,(path,whole,len(roots),len(modeled))
            for ent in world['instances']:
                if ent['id'] not in roots:
                    continue
                node = roots[ent['id']]
                x,y,z = ent['position']
                expected_position = (x,z+ent.get('elevation',0),-y)
                assert math.dist(node['translation'],expected_position)<1e-5,(path,ent['id'],node['translation'],expected_position)
                assert abs(math.remainder(node['extras']['renderYaw']-ent['yaw'],math.tau))<1e-5,(path,ent['id'])
            cuts = {entry['id']:node['extras']['floorFragments'] for node in doc['nodes']
                    for entry in node.get('extras',{}).get('openingSources',[])}
            assert cuts.keys()==apertures and all(fragments!=[[0,0,1,1]] for fragments in cuts.values())
            for uid in roots:
                totals[records[uid]['prototype']]['whole' if whole else 'region'] += 1
        print(path,len(uids),len(modeled),len(apertures),flush=True)
    for row in expected['families']:
        if row['id'] in ids:
            measured = totals[row['id']]
            assert measured['saved']==sum(row['counts'].values()) and measured['covered']==row['counts'].get('covered',0)
    report = dict(maps=len(maps),painted=painted,totals=totals,savedYawDegrees=rotations,rejected=rejects)
    assert not rejects, rejects
    (output/(target.name+'-replay.json')).write_text(json.dumps(report,indent=2))
    print(target,json.dumps(report),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    verify(parser.parse_args().output)
