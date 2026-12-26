"""Replay the four fixed lower-deck switches through all six ramp deployment steps."""
import argparse
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import struct

import numpy as np

import build_models as bm
import inventory
import scene
from author_architecture_mohawk_controls import HEIGHT
from author_architecture_mohawk_lower_controls import OUTPUT
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes


def bounds(doc, root):
    vertices = []
    def visit(node,parent):
        x,y,z,w = node.get('rotation',(0,0,0,1))
        matrix = np.eye(4)
        matrix[:3,:3] = np.array([[1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y)],
                                  [2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x)],
                                  [2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)]])*node.get('scale',(1,1,1))
        matrix[:3,3] = node.get('translation',(0,0,0))
        matrix = parent @ matrix
        if 'mesh' in node:
            for primitive in doc['meshes'][node['mesh']]['primitives']:
                pos = doc['accessors'][primitive['attributes']['POSITION']]
                corners = np.array(list(product(*zip(pos['min'],pos['max']))))
                vertices.extend(corners @ matrix[:3,:3].T + matrix[:3,3])
        for i in node.get('children',[]):
            visit(doc['nodes'][i],matrix)
    visit(root,np.eye(4))
    return np.min(vertices,axis=0),np.max(vertices,axis=0)


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    controls = bm.load_models(OUTPUT)
    by_ref = {ref:m for m in controls for ref in m['sourcePrototypes']}
    models = controls + bm.load_models(bm.WORLD_SOURCE/'colony_architecture_mohawk_lower_ramp.yml')
    models += bm.load_models(bm.WORLD_SOURCE/'garrison_topology_studies_cloud.yml',scene_model_ids={'CMU3DTopologyStairsFlightStudyCloud'})
    catalog = json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    owners = {r for m in models for r in m['sourcePrototypes']}
    resolver = inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defs = {ref:inventory.component_map(resolver.resolve(ref)) for ref in owners}
    catalog['prototypes'] = [r for r in catalog['prototypes'] if r['id'] in owners]
    scene.READ_COMPONENTS.add('MohawkRampSegment')
    art = Sources()
    reports = []
    for path in sorted((bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Dropships/Mohawk').glob('*_lower.yml')):
        h,records = scene.read_map(path)
        uid, = [u for u,r in records.items() if r['prototype'] in by_ref]
        switch = by_ref[records[uid]['prototype']]
        segments = {u:{**defs[r['prototype']]['MohawkRampSegment'],**r['components'].get('MohawkRampSegment',{})}
                    for u,r in records.items() if 'MohawkRampSegment' in defs.get(r['prototype'],{})}
        curve, = {tuple(s['heightCurve']) for s in segments.values() if s.get('heightCurve')}
        xf = records[uid]['components']['Transform']
        x,y = scene.finite_vector(xf['pos'])
        adjacent = set()
        for other,record in records.items():
            t = record['components'].get('Transform',{})
            xx,yy = scene.finite_vector(t.get('pos','0,0'))
            if other!=uid and t.get('parent')==xf['parent'] and max(abs(xx-x),abs(yy-y))<=1.001:
                adjacent.add(other)
        assert len(adjacent)==3 and adjacent <= segments.keys(),(path,adjacent)
        for step in range(6):
            copy = deepcopy(records)
            active = {uid}
            for u,s in segments.items():
                stage = s.get('stage',0)
                edge = step in (2,3) and step==stage
                if stage>=step and not edge:
                    continue
                active.add(u)
                layer, = defs[copy[u]['prototype']]['Sprite']['layers']
                copy[u]['components']['Sprite'] = dict(layers=[{**layer,'visible':True}])
                heights = curve if edge else s.get('heightCurve')
                if heights:
                    copy[u]['components']['CMUZLevelHighGround'] = dict(heightCurve=list(heights),stick=True)
            data = scene.build_scene(h,copy,catalog,models,defs)
            data['instances'] = [e for e in data['instances'] if e['id'] in active]
            data['map']['path'] = path.relative_to(bm.ROOT).as_posix()
            data['tiles'] = []
            for mode in ('region','whole'):
                raw,_ = export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
                file = out/f'{path.stem}-{step}-{mode}.glb'
                file.write_bytes(raw)
                roots,trace = placed_meshes(file)
                assert set(roots)==active,(path,step,set(roots)^active)
                doc = json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
                lo,hi = bounds(doc,roots[uid])
                for u in active-{uid}:
                    low,high = bounds(doc,roots[u])
                    assert np.min(np.minimum(hi,high)-np.maximum(lo,low))<1e-5,(path,step,uid,u)
                points = np.array([((x-15.5)/32,HEIGHT+(15.5-y)/32) for y in range(32) for x in range(32)])
                front_depth,paint = trace(roots[uid],points,front=True,highest=True)
                source = np.array(art.frame(switch['referenceRsi'],'ramp_control')).reshape(-1,4)
                mask = source[:,3]>0
                assert np.array_equal(paint[mask],source[mask])
                back_depth,back = trace(roots[uid],points,front=True,underside=True,lowest=True)
                assert np.array_equal(back[:,3]>0,mask) and np.array_equal(paint[:,3]>0,mask)
                origin = np.array(roots[uid].get('translation',[0,0,0]))
                outside_visible = np.ones(mask.sum(), dtype=bool)
                cabin_visible = outside_visible.copy()
                for other in active-{uid}:
                    offset = np.array(roots[other].get('translation',[0,0,0]))-origin
                    query = points[mask]-offset[:2]
                    f,front_color = trace(roots[other],query,front=True,highest=True)
                    b,back_color = trace(roots[other],query,front=True,lowest=True)
                    outside_visible &= (front_color[:,3]==0) | (f+offset[2]<front_depth[mask]+1e-5)
                    cabin_visible &= (back_color[:,3]==0) | (b+offset[2]>back_depth[mask]-1e-5)
                if step==0:
                    assert outside_visible.all() and cabin_visible.all()
                assert lo[1]>1 and np.all(hi>lo)
                reports.append(dict(path=data['map']['path'],uid=uid,step=step,mode=mode,pixels=int(mask.sum()),
                                    visibleSegments=len(active)-1,outsideVisiblePixels=int(outside_visible.sum()),cabinVisiblePixels=int(cabin_visible.sum()),
                                    permanentNeighbors=[],retractableNeighbors=sorted(adjacent),caseDepth=float(hi[2]-lo[2])))
    assert len(reports)==48
    assets = {}
    for model in controls:
        raw = bm.glb_bytes(model)
        name = model['id']+'.glb'
        (out/name).write_bytes(raw)
        assets[name] = sha256(raw).hexdigest()
    (out/'snapshot.json').write_text(json.dumps(assets,indent=2)+'\n')
    (out/'review.json').write_text(json.dumps(reports,indent=2)+'\n')
    print('4 switches, 6 ramp steps, 2 exports per step')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
