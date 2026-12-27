"""Check the six shuttle desk bases and two fixed cargo screens in the three support states."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from button_animation_review import LENGTH, flick_timeline
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_table_terminals import furniture_defaults
from verify_architecture_hunter_reactor_desk import check_paint
from verify_architecture_hunter_shelf_equipment import exported_solids


def check_lockdown_clips(file, model, art, rays):
    overlay=art.frame(model['referenceRsi'],'doorctrl-p')
    checks=[]
    for state,name in [('doorctrl','Idle'),('doorctrl1','Press'),('doorctrl-denied','Denied')]:
        entry=next(s for s in art.metadata[model['referenceRsi']]['states'] if s['name']==state)
        changes=[(0,0)] if name=='Idle' else flick_timeline(entry['delays'][0])
        for unpowered in (False,True):
            clip=name+('Unpowered' if unpowered else '')
            for time,index in changes+[(LENGTH,0)]:
                expected='doorctrl' if time==LENGTH else state
                frame=art.frame(model['referenceRsi'],expected,frame=index)
                if unpowered:
                    frame=Image.alpha_composite(frame,overlay)
                roots,trace=placed_meshes(file,standalone=True,animation=clip,seconds=time+.0001)
                check_paint(roots[None],trace,rays,frame)
                checks.append(dict(clip=clip,seconds=time,state=expected,frame=index))
    return checks


def main(out, flight=False, lockdown=False, health=False):
    out.mkdir(exist_ok=True,parents=True)
    banks=json.loads((GENERATED/'architecture-hunter-shuttle-console-banks.json').read_bytes())['banks']
    models=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_shuttle_desks.yml')
    own=models.copy()
    floor='CMUYautjaStructureHunterFloorsHunterTile2West'
    base='CMUYautjaHunterShuttleConsoleBase'
    screen='CMUYautjaHunterShuttleSupplyTerminal'
    selected={base,screen,floor}
    if flight or lockdown or health:
        console,=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_shuttle_flight.yml')
        models.append(console)
        own=[console]
        selected.update(console['sourcePrototypes'])
    if lockdown or health:
        control,=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_shuttle_lockdown.yml')
        models.append(control)
        own=[control]
        selected.update(control['sourcePrototypes'])
    if health:
        own=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_shuttle_health.yml')
        models.extend(own)
        selected.update(ref for m in own for ref in m['sourcePrototypes'])
    models+=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_shuttle_overlays.yml',scene_model_ids={'CMU3DShuttleDeck'+floor+'West'})
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    defaults=furniture_defaults(selected,catalog)
    art=Sources()
    stock={ref:np.asarray(art.frame(m['referenceRsi'],m['referenceState'])).reshape(-1,4)
           for m in own for ref in m['sourcePrototypes']}
    j,i=np.indices((32,32))
    rays=np.c_[(i.ravel()-15.5)/32,(j.ravel()-15.5)/32]
    checks=[]
    hashes={}
    for bank in banks:
        path=bank['path']
        placed={r['uid']:r for r in bank['placements'] if r['prototype'] in selected}
        decks={r['cellBase']:u for u,r in placed.items() if r['prototype']==floor}
        header,records=scene.read_map(bm.ROOT/path)
        for stage,omitted in [('saved',()),('bare',(floor,)),('without-tables',(base,)),('bare-floor',(base,floor))]:
            ids={u for u,r in placed.items() if r['prototype'] not in omitted}
            snapshot={k:v for k,v in records.items() if k in ids or {'MapGrid','Map'} & v['components'].keys()}
            data=scene.build_scene(header,snapshot,catalog,models,defaults)
            data['map']['path']=path
            data['tiles']=[]
            data['instances']=[e for e in data['instances'] if e['id'] in ids]
            assert all(e['matchKind']=='exact' for e in data['instances'])
            for mode in ('region','whole'):
                raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
                file=out/f'{Path(path).stem}-{stage}-{mode}.glb'
                file.write_bytes(raw)
                hashes[file.name]=sha256(raw).hexdigest()
                nodes,trace=placed_meshes(file)
                assert set(nodes)==ids
                for uid in sorted(ids):
                    r=placed[uid]
                    ref=r['prototype']
                    if ref not in stock:
                        continue
                    n=nodes[uid]
                    x,z,y=n['translation']
                    assert np.allclose([x,-y],np.add(r['position'],r['spriteOffset']),rtol=0,atol=1e-6)
                    high,color=trace(n,rays,highest=True)
                    low,_=trace(n,rays,lowest=True)
                    paint=stock[ref]
                    mask=paint[:,3]>0
                    assert np.array_equal(color[mask],paint[mask]) and not color[~mask,3].any(),(uid,stage)
                    if health:
                        unlit,_=trace(n,rays,highest=True,unlit_only=True)
                        assert np.array_equal(unlit,high),(uid,stage,'unshaded paint')
                    if ref==base:
                        support=decks[uid] if stage=='saved' else None
                    elif base not in omitted:
                        support=r['cellBase']
                    else:
                        support=decks[r['cellBase']] if floor not in omitted else None
                    clearance=.002 if support is not None and placed[support]['prototype']==base else 0
                    base_height=z+low[mask].min()
                    resting=mask & np.isclose(low+z,base_height,rtol=0,atol=1e-6)
                    if support is None:
                        assert abs(base_height)<1e-6,(uid,base_height)
                    else:
                        host=nodes[support]
                        delta=np.array(n['translation'])-host['translation']
                        top,_=trace(host,rays+delta[[0,2]],highest=True)
                        gap=(low+delta[1])-top
                        assert np.allclose(gap[resting],clearance,rtol=0,atol=1e-6) and not np.any(gap[mask]<-1e-6),(uid,stage)
                    checks.append(dict(path=path,uid=uid,mode=mode,stage=stage,host=support,
                                       stockPixels=int(mask.sum()),footPixels=int(resting.sum()),bottom=round(float(base_height),6),
                                       supportClearance=clearance))
                    if flight or lockdown or health:
                        solids=exported_solids(raw,nodes)
                        device=solids.pop(uid)
                        for neighbor,parts in solids.items():
                            overlap=np.minimum(device[:,None,1],parts[:,1])-np.maximum(device[:,None,0],parts[:,0])
                            assert not (overlap>1e-6).all(axis=2).any(),(path,stage,uid,neighbor)
                        checks[-1].update(checkedNeighbors=sorted(solids),solidIntersections=0)
    animation_checks=[]
    for m in own:
        raw=bm.glb_bytes(m)
        file=out/(m['id']+'.glb')
        file.write_bytes(raw)
        hashes[file.name]=sha256(raw).hexdigest()
        if lockdown:
            animation_checks=check_lockdown_clips(file,m,art,rays)
        if flight or health:
            state=m['referenceState']
            direction=m.get('referenceDirection',0)
            delays=next(s for s in art.metadata[m['referenceRsi']]['states'] if s['name']==state)['delays'][direction]
            assert delays==m['spriteStates'][state]['delays']
            for index in range(len(delays)):
                roots,trace=placed_meshes(file,standalone=True,animation=state,seconds=sum(delays[:index])+.001)
                check_paint(roots[None],trace,rays,art.frame(m['referenceRsi'],state,direction,frame=index))
                if health:
                    unlit,_=trace(roots[None],rays,highest=True,unlit_only=True)
                    top,_=trace(roots[None],rays,highest=True)
                    assert np.array_equal(unlit,top),(m['id'],index)
                animation_checks.append(dict(model=m['id'],direction=direction,state=state,frame=index))
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    review=dict(placements=checks,snapshot=hashes)
    if animation_checks:
        review['animationSamples']=animation_checks
    (out/'review.json').write_text(json.dumps(review,indent=2)+'\n')
    print(len(checks),'placement checks across both exports and support states')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    controls=parser.add_mutually_exclusive_group()
    controls.add_argument('--flight',action='store_true')
    controls.add_argument('--lockdown',action='store_true')
    controls.add_argument('--health',action='store_true')
    args=parser.parse_args()
    main(args.out,args.flight,args.lockdown,args.health)
