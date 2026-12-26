"""Verify side supply terminals, their key trays and each shared mounting panel."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_hunter_side_terminals import targets
from author_redux_coverage import Sources
from hunter_rack_placement import resolve_screen_mounts
from measure_architecture_hunter_transformers import build_context
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids


def main(directory,build):
    directory.mkdir(exist_ok=True,parents=True)
    sites = targets()
    art = Sources()
    rows,hashes,removals,items = [],{},[],[]
    if build:
        catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
        for model in (bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_side_terminals.yml')+
                      bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_terminal_props.yml')):
            (directory/(model['id']+'.glb')).write_bytes(bm.glb_bytes(model))
    for path in sorted({r['path'] for r,_ in sites}):
        header,records = scene.read_map(bm.ROOT/path)
        current = [(r,h) for r,h in sites if r['path']==path]
        hosts = {}
        for r,h in current:
            host, = [n['uid'] for n in r['neighbors']['paintedCenter'] if str(n['uid']) in h['hosts']]
            hosts[r['uid']] = host
        if build:
            build_context(directory,path,header,records,{uid:records[uid] for uid in hosts},catalog)
        for mode in ('region','whole'):
            f = directory/f'{Path(path).stem}-{mode}.glb'
            raw = f.read_bytes()
            hashes[f.name] = sha256(raw).hexdigest()
            nodes,trace = placed_meshes(f)
            solids = {u:exported_solids(raw,{u:n})[u] for u,n in nodes.items()}
            if path.endswith('/huntership.yml'):
                for item,table,state,src,dx,dy,expected in (
                    (202340,204459,'screwdriver','hunter/pred_gear.rsi',0,-4,115),
                    (202199,204471,'communicator','radio.rsi',5,4,105)):
                    node=nodes[item]
                    assert node['extras']['modelId']=='CMU3DHunterTerminal'+state.title()
                    tx,_,tz=nodes[table]['translation']
                    assert np.allclose(node['translation'],[tx+dx/32,.862,tz-dy/32],rtol=0,atol=1e-6)
                    img=np.asarray(art.frame('CMU14/HunterShip/obj/items/'+src,state))
                    iy,ix=np.where(img[:,:,3]>0)
                    points=np.c_[(ix-15.5)/32,(iy-15.5)/32]
                    _,colors=trace(node,points,highest=True)
                    assert np.array_equal(colors,img[iy,ix])
                    level,_=trace(nodes[table],points+[dx/32,-dy/32],highest=True)
                    assert int(np.isclose(level,.86).sum())==expected and np.isfinite(level).all()
                    assert level.max()<=.860001
                    body=solids[item]
                    gaps={}
                    for other,peer in solids.items():
                        if item==other:
                            continue
                        span=np.minimum(body[:,None,1],peer[None,:,1])-np.maximum(body[:,None,0],peer[None,:,0])
                        assert not (span>1e-6).all(axis=2).any(),(item,other)
                        shared=(span[:,:,[0,2]]>1e-6).all(axis=2)
                        if other in hosts and shared.any():
                            gaps[other]=round(float(-span[:,:,1][shared].max()),6)
                    items.append(dict(path=path,uid=item,mode=mode,table=table,sourcePixels=len(ix),
                                      supportedSamples=expected,tableBias=.002,trayClearance=gaps))
            for r,h in current:
                uid = r['uid']
                host = hosts[uid]
                root,wall = nodes[uid],nodes[host]
                east = r['spriteDirectionOverride']=='East'
                assert root['extras']['modelId']=='CMU3DHunterSideTerminal'+r['prototype'].split('SupplyTerminal')[1]
                x,y = r['position']
                dy = round(32*r['spriteOffset'][1])/32
                assert root['translation']==[x,0,-y-dy]
                stock=np.asarray(art.frame(SOURCE,'terminal',2 if east else 3))
                py,px=np.where(stock[:,:,3]>0)
                col=px if east else 31-px
                tray=(col<=14)&(py>=11)
                key_rays=np.c_[((px[tray]+.5) if east else (px[tray]-31.5))/32,
                               (2+(py[tray]-17.5)*13/14)/32]
                top,keys=trace(root,key_rays,highest=True)
                # The last two columns of keys tuck under the bezel.
                exposed=col[tray]<=12
                assert np.array_equal(keys[exposed],stock[py[tray],px[tray]][exposed])
                _,under=trace(root,key_rays,lowest=True)
                assert np.array_equal(under,stock[py[tray],px[tray]])
                assert not np.any(under[~exposed,0] > under[~exposed,1]*1.6)
                assert np.allclose(top[exposed],1.46-8.5/32)
                rays=np.c_[(4.5-(23.5-col[~tray])*13/10)/32,1.46+(31-col[~tray]-py[~tray])/32]
                front,paint=trace(root,rays,side=True,lowest=east,highest=not east)
                assert np.array_equal(paint,stock[py[~tray],px[~tray]]),uid
                wx,wz,wy=wall['translation']
                u,v=np.meshgrid((np.arange(6)-4.5)/32,1.46+(np.arange(8)-3.5)/32)
                pad=np.c_[u.ravel(),v.ravel()]
                back,_=trace(root,pad,side=True,highest=east,lowest=not east)
                support,_=trace(wall,pad+[y+dy+wy,-wz],side=True,lowest=east,highest=not east)
                assert np.allclose(wx+support,back+x,atol=1e-6,rtol=0),uid
                assert np.allclose(back+x,h['hullX'],atol=1e-6,rtol=0)
                case = solids[uid]
                for other,peer in solids.items():
                    if uid==other:
                        continue
                    span = np.minimum(case[:,None,1],peer[None,:,1])-np.maximum(case[:,None,0],peer[None,:,0])
                    assert not (span>1e-6).all(axis=2).any(),(uid,other)
                rows.append(dict(path=path,mode=mode,uid=uid,host=host,displaySamples=len(rays),
                                 exposedTraySamples=int(exposed.sum()),padSamples=len(pad),
                                 unexported=sorted({n['uid'] for group in r['neighbors'].values()
                                                    for n in group if n['uid'] not in nodes})))
            for removed in set(hosts.values()):
                instances = []
                for uid in (set(hosts)|set(hosts.values()))-{removed}:
                    t = records[uid]['components']['Transform']
                    instances.append(dict(id=uid,prototype=records[uid]['prototype'],matchKind='exact',
                                          modelId=nodes[uid]['extras']['modelId'],position=[*scene.finite_vector(t['pos']),0]))
                resolve_screen_mounts(instances,records,{})
                disabled = sorted(e['id'] for e in instances if e['modelId'] is None)
                assert disabled==sorted(u for u,h in hosts.items() if h==removed)
                removals.append(dict(path=path,mode=mode,hull=removed,disabled=disabled))
    assert len(rows)==28 and len(removals)==22 and len(items)==4
    assert [r|{'mode':'whole'} for r in items if r['mode']=='region']==[r for r in items if r['mode']=='whole']
    assert [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
    (GENERATED/'architecture-hunter-side-terminals-review.json').write_text(
        json.dumps(dict(placements=rows,items=items,removals=removals,exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--build',action='store_true')
    args = parser.parse_args()
    main(args.directory,args.build)
