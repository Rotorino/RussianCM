"""Replay saved orbital chair/console pairs and report the meshes available for joint review."""
import argparse
import json
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image

import build_models as bm
import inventory
import scene
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_printed_mounts import read_mount_cells

CHAIR = 'RMCOrbitalCannonChair'
LOADER = 'RMCOrbitalCannonComputer'
ANTI_AIR = 'RMCShipAntiAirConsole'
OWNERS = {CHAIR, LOADER, ANTI_AIR}


def saved_members(path):
    selected = []
    for group in re.split(rb'(?m)^- proto: *', path.read_bytes())[1:]:
        owner = group.partition(b'\n')[0].decode().strip()
        if owner in OWNERS:
            selected.extend(dict(uid=int(uid), neighbors=[]) for uid in
                            re.findall(rb'(?m)^  - uid: (\d+)', group))
    return selected


def main(output):
    output.mkdir(exist_ok=True, parents=True)
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    defaults = {owner: inventory.component_map(resolver.resolve(owner)) for owner in OWNERS}
    references = set(OWNERS)
    for row in catalog['prototypes']:
        if row['id'] in OWNERS:
            references.update(row['ancestors'])
    models = []
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        body = path.read_bytes()
        if any(ref.encode() in body for ref in references):
            files = list(bm.model_files(path))
            selected = {m['id'] for _,rows in files for m in rows if references.intersection(m.get('sourcePrototypes',[]))}
            for _,rows in files:
                for model in rows:
                    if model['id'] in selected:
                        selected.update(model.get('directionalModels',[]))
            models.extend(bm.load_models(parsed_files=files,scene_model_ids=selected))
    art = Sources()
    results = []
    for name in sorted({m['path'] for m in catalog['maps'] if CHAIR in m['prototypeCounts']}):
        path = bm.ROOT/name
        members = saved_members(path)
        header, records = read_mount_cells(path, members, catalog)
        data = scene.build_scene(header, records, catalog, models, defaults)
        active = {r['uid'] for r in members}
        data['instances'] = [e for e in data['instances'] if e['id'] in active]
        data['tiles'] = []
        data['map']['path'] = name
        exports = {}
        for mode in ('region', 'whole'):
            raw, _ = export_region(data, models, [0,0,0], 100000, False, False,
                                   all_levels=True, whole_scene=mode=='whole')
            dest = output/(path.stem+'-'+mode+'.glb')
            dest.write_bytes(raw)
            exports[mode] = placed_meshes(dest)
        for uid in sorted(active):
            if records[uid]['prototype'] != CHAIR:
                continue
            xf = records[uid]['components']['Transform']
            other, = (i for i in active if records[i]['prototype'] in (LOADER, ANTI_AIR) and
                      all(records[i]['components']['Transform'].get(k)==xf.get(k) for k in ('parent','pos')))
            owner = records[other]['prototype']
            sprite = defaults[owner]['Sprite']
            states = [sprite['state']] if owner==LOADER else [layer['state'] for layer in sprite['layers']]
            direction = (0,2,1,3)[round(scene.radians(xf['rot'])/(math.pi/2))%4]
            chair = art.frame(defaults[CHAIR]['Sprite']['sprite'], 'ob_chair', direction)
            foot = chair.getbbox()[3]
            points = np.array([((x-15.5)/32,(foot-y-.5)/32) for y in range(32) for x in range(32)])
            preview = Image.new('RGBA',(32*len(states),32))
            coverage = []
            for i, state in enumerate(states):
                base = art.frame(sprite['sprite'],state)
                coverage.append(int(np.count_nonzero((np.asarray(base)[:,:,3]>0)&(np.asarray(chair)[:,:,3]>0))))
                preview.paste(Image.alpha_composite(base,chair),(32*i,0))
            preview.save(output/f'{path.stem}-{uid}-source.png')
            geometry = {}
            for mode,(roots,trace) in exports.items():
                assert roots[uid]['extras']['matchKind']=='exact'
                _, paint = trace(roots[uid],points,front=True,highest=True)
                reconstructed = Image.fromarray(paint.reshape(32,32,4))
                for state in states:
                    base = art.frame(sprite['sprite'],state)
                    assert Image.alpha_composite(base,reconstructed).tobytes()==Image.alpha_composite(base,chair).tobytes()
                geometry[mode] = roots[other]['extras']['modelId'] if other in roots else None
            results.append(dict(path=name, chair=uid, console=other, consolePrototype=owner,
                                grid=xf['parent'], position=xf['pos'], states=states,
                                overlappingSourcePixels=coverage, consoleMesh=geometry))
    assert len(results)==6
    (output/'joint-review.json').write_text(json.dumps(results,indent=2)+'\n',encoding='utf-8')
    print(len(results),'pairs;',sum(all(r['consoleMesh'].values()) for r in results),'with two authored meshes')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    main(parser.parse_args().output)
