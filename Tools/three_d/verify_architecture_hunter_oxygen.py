"""Replay all five oxygen placements alongside the ten furnished machinery cells."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from measure_architecture_hunter_transformers import build_context
from planet_placed_glb_check import placed_meshes
import scene
from verify_architecture_hunter_bay_glass import main as verify_glass
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import furniture_defaults


def check_ports(sites,catalog):
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_oxygen.yml')
    refs = {ref for model in models for ref in model['sourcePrototypes']}
    defaults = furniture_defaults(refs,catalog)
    rows = []
    for site in sites:
        if 'Offset' not in site['prototype']:
            continue
        header,records = scene.read_map(bm.ROOT/site['path'])
        port, = [n['uid'] for n in site['neighbors'] if n['prototype']=='CMUHunterShipPlacedGasPortMapConnectorNorth']
        saved = {u:r for u,r in records.items() if u in (site['uid'],port) or {'Map','MapGrid'} & r['components'].keys()}
        for change in ('saved','unanchored','missingOwner','differentLayer','removed'):
            snap = dict(saved)
            snap[port] = deepcopy(saved[port])
            if change=='unanchored':
                snap[port]['components']['Transform']['anchored']=False
            elif change=='missingOwner':
                snap[port]['missingComponents']=['SubFloorHide']
            elif change=='differentLayer':
                snap[port]['components']['SubFloorHide']={'visibleLayers':['other']}
            elif change=='removed':
                del snap[port]
            instances={e['id']:e for e in scene.build_scene(header,snap,catalog,models,defaults)['instances']}
            body=instances[site['uid']]['modelId']
            plate=instances.get(port,{}).get('modelId')
            assert body=='CMU3DHunterOxygenOffset'+('RaisedDeck' if change=='saved' else '')
            assert plate==('CMU3DHunterOxygenPort' if change=='saved' else None)
            rows.append(dict(uid=site['uid'],port=port,case=change,body=body,plate=plate))
    assert len(rows)==10
    (GENERATED/'architecture-hunter-oxygen-port-selection.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf-8')


def main(directory, rebuild):
    directory.mkdir(exist_ok=True, parents=True)
    sites = json.loads((GENERATED/'architecture-hunter-oxygen-bays.json').read_bytes())['placements']
    guards = json.loads((GENERATED/'architecture-hunter-bay-glass.json').read_bytes())['placements']
    models = [m for _, group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_oxygen.yml')
              for m in group if m['type'] == 'cmu3DModel']
    by_ref = {m['referencePrototype']: m for m in models if m['sourcePrototypes']}
    if rebuild:
        catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
        check_ports(sites,catalog)
        cooling = json.loads((GENERATED/'architecture-hunter-cooling.json').read_bytes())['placements']
        for name in ('hunter_oxygen','hunter_lower_power','hunter_bay_glass','hunter_cooling'):
            for model in bm.load_models(bm.WORLD_SOURCE/f'colony_architecture_{name}.yml'):
                (directory/(model['id']+'.glb')).write_bytes(bm.glb_bytes(model))
        for path in sorted({s['path'] for s in sites}):
            header, records = scene.read_map(bm.ROOT/path)
            units = {s['uid']:records[s['uid']] for s in sites+guards+cooling if s['path'] == path}
            build_context(directory, path, header, records, units, catalog)
    verify_glass(directory)
    rows, hashes = [], {}
    art = Sources()
    for path in sorted({s['path'] for s in sites}):
        for mode in ('region','whole'):
            f = directory/f'{Path(path).stem}-{mode}.glb'
            raw = f.read_bytes()
            hashes[f.name] = sha256(raw).hexdigest()
            nodes,trace = placed_meshes(f)
            all_boxes = {uid: exported_solids(raw,{uid:node})[uid] for uid,node in nodes.items()}
            for s in (s for s in sites if s['path']==path):
                uid = s['uid']
                node = nodes[uid]
                model = by_ref[s['prototype']]
                ports = [n['uid'] for n in s['neighbors'] if n['prototype']=='CMUHunterShipPlacedGasPortMapConnectorNorth']
                assert len(ports) == int('Offset' in model['id'])
                assert node['extras']['modelId'] == model['id'] + ('RaisedDeck' if ports else '')
                x,h,z = node['translation']
                assert np.allclose([x,-z], np.array(s['position'])+scene.finite_vector(model['groundOffset']),
                                   rtol=0, atol=1e-6) and h == 0
                im = np.asarray(art.frame(model['referenceRsi'], 'blue'))
                y,xs = np.where(im[:,:,3]>0)
                rays = np.c_[(xs-15.5)/32,(31.5-y)/32]
                front,color = trace(node,rays,front=True,highest=True)
                assert np.array_equal(color,im[y,xs]), (uid,int(np.any(color!=im[y,xs],axis=1).sum()))
                boxes = all_boxes[uid]
                assert abs(boxes[:,0,1].min() - (1/64 if ports else 0)) < 1e-6
                port_pixels = bearing = base_area = 0
                if ports:
                    peer = nodes[ports[0]]
                    assert peer['extras']['modelId']=='CMU3DHunterOxygenPort'
                    assert np.allclose(peer['translation'],[s['position'][0],0,-s['position'][1]],rtol=0,atol=1e-6)
                    plate = np.asarray(art.frame('CMU14/HunterShip/obj/pipes/connector.rsi','map_connector',1))
                    line = np.asarray(art.frame('Structures/Piping/Atmospherics/pipe.rsi','pipeUnaryConnectors',1))
                    assert (line[:,:,3]>0).sum()==49 and np.all(plate[:,:,3][line[:,:,3]>0]==255)
                    py,px = np.where(plate[:,:,3]>0)
                    levels,paint = trace(peer,np.c_[(px-15.5)/32,(py-15.5)/32],highest=True)
                    assert np.allclose(levels,1/64) and np.array_equal(paint,plate[py,px])
                    port_pixels = len(px)
                    socket = all_boxes[ports[0]]
                    for foot in boxes[np.abs(boxes[:,0,1]-1/64)<1e-6]:
                        horizontal = np.minimum(foot[1],socket[:,1])-np.maximum(foot[0],socket[:,0])
                        area = np.prod(np.maximum(horizontal[:,[0,2]],0),axis=1).sum()
                        # The seven-pixel foot overhangs the five-pixel neck by one pixel
                        # on either side. Check the supported center and both overhangs.
                        center = foot.mean(axis=0)[[0,2]]
                        assert np.any(((socket[:,0][:,[0,2]] < center)&(center < socket[:,1][:,[0,2]])).all(axis=1))
                        neck, = socket[np.isclose(socket[:,1,0]-socket[:,0,0],5/32)]
                        assert np.allclose([neck[0,0]-foot[0,0],foot[1,0]-neck[1,0]],1/32)
                        base_area += float(np.prod((foot[1]-foot[0])[[0,2]]))
                        assert abs(base_area-area-2/32*(neck[1,2]-foot[0,2])) < 1e-6
                        bearing += float(area)
                    assert bearing > 0
                    for other,other_boxes in all_boxes.items():
                        if other==ports[0]:
                            continue
                        span = np.minimum(socket[:,None,1],other_boxes[None,:,1])-np.maximum(socket[:,None,0],other_boxes[None,:,0])
                        assert not (span>1e-6).all(axis=2).any(), (ports[0],other)
                hits = {}
                for other,peer in nodes.items():
                    px,_,pz = peer['translation']
                    if other == uid or abs(px-x)>2 or abs(pz-z)>2:
                        continue
                    nearby = all_boxes[other]
                    spans = np.minimum(boxes[:,None,1],nearby[None,:,1])-np.maximum(boxes[:,None,0],nearby[None,:,0])
                    if (count := int((spans>1e-6).all(axis=2).sum())):
                        hits[other] = count
                panes = [r['pane'] for r in guards if r['uid']==uid and r['mode']==mode]
                if panes:
                    pane, = panes
                    depth,glass = trace(nodes[pane],rays,front=True,highest=True)
                    assert np.all(depth[glass[:,3]>0] > front[glass[:,3]>0])
                    assert int(((glass[:,3]>0)&(glass[:,3]<255)).sum()) == 280
                rows.append(dict(path=path,uid=uid,mode=mode,painted=len(xs),panes=panes,solidIntersections=hits,
                                 ports=ports,portPixels=port_pixels,footContact=round(bearing,8),
                                 footArea=round(base_area,8),bearingFraction=round(bearing/base_area,6) if ports else None,
                                 unexported=[n for n in s['neighbors'] if n['uid'] not in nodes]))
    assert len(rows)==10 and [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
    (GENERATED/'architecture-hunter-oxygen-fit.json').write_text(
        json.dumps(dict(placements=rows,exports=hashes),indent=2)+'\n',encoding='utf-8')
    assert not any(r['solidIntersections'] for r in rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--build',action='store_true')
    args = parser.parse_args()
    main(args.directory,args.build)
