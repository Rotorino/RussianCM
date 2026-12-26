"""Replay the five-piece Hunter reactor desk and the full stock display cycle."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_console_ensembles import SOURCE
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import desk_inputs


def check_paint(node, trace, points, image):
    _,paint=trace(node,points,highest=True)
    stock=np.asarray(image).reshape(-1,4)
    opaque=stock[:,3]>0
    assert np.array_equal(paint[opaque],stock[opaque]) and not paint[~opaque,3].any()


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    path,rows,hosts,ids,header,records,catalog,defaults,models=desk_inputs(include_reactor=True)
    tables=set(hosts.values())
    uid,=ids-tables-set(hosts)
    model,=(m for m in models if m['id']=='CMU3DHunterReactorDesk')
    art=Sources()
    yy,xx=np.indices((32,32))
    points=np.c_[((xx-15.5)/32).ravel(),((yy-15.5)/32).ravel()]
    stock=art.frame(SOURCE,'overwatch')
    snapshots={}
    checks=[]
    stages=[('saved',set()),('without-tables',tables),*((f'without-{t}',{t}) for t in sorted(tables))]
    for stage,removed in stages:
        active=ids-removed
        snapshot={k:v for k,v in records.items() if k not in removed}
        data=scene.build_scene(header,snapshot,catalog,models,defaults)
        data['tiles']=[]
        data['map']['path']=path
        data['instances']=[e for e in data['instances'] if e['id'] in active]
        assert all(e['matchKind']=='exact' and e['modelId'] for e in data['instances'])
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
            file=out/(stage+'-'+mode+'.glb')
            file.write_bytes(raw)
            snapshots[file.name]=sha256(raw).hexdigest()
            nodes,trace=placed_meshes(file)
            assert set(nodes)==active
            root=nodes[uid]
            x,h,z=root['translation']
            assert abs(h-(.862 if tables-removed else 0))<1e-6,(stage,h)
            check_paint(root,trace,points,stock)
            bounds=exported_solids(raw,nodes)
            for other in active-{uid}:
                a,b=bounds[uid],bounds[other]
                common=np.minimum(a[:,None,1],b[None,:,1])-np.maximum(a[:,None,0],b[None,:,0])
                assert not (common>1e-6).all(axis=2).any(),(stage,mode,uid,other)
            foot,_=trace(root,points,lowest=True)
            feet=np.isclose(foot,0)
            assert feet.sum()==629
            table_contacts={}
            for table in tables-removed:
                tx,th,tz=nodes[table]['translation']
                top,_=trace(nodes[table],points+[x-tx,z-tz],highest=True)
                table_contacts[table]=int((feet & np.isclose(h+foot-th-top,.002,atol=1e-6)).sum())
                assert table_contacts[table]==(314 if table==103850 else 315)
            recesses={}
            if stage=='saved':
                top,_=trace(root,points,highest=True)
                for row in rows:
                    terminal=nodes[row['uid']]
                    tx,th,tz=terminal['translation']
                    bottom,_=trace(terminal,points+[x-tx,z-tz],lowest=True)
                    both=np.isfinite(bottom)&np.isfinite(top)
                    gap=th+bottom[both]-h-top[both]
                    assert len(gap) in (10,11) and np.allclose(gap,1/64,atol=1e-6)
                    recesses[row['uid']]=dict(sharedPixels=len(gap),clearance=float(gap.min()))
            checks.append(dict(uid=uid,stage=stage,mode=mode,height=h,tableContacts=table_contacts,recesses=recesses))
    file=out/(model['id']+'.glb')
    binary=bm.glb_bytes(model)
    file.write_bytes(binary)
    snapshots[file.name]=sha256(binary).hexdigest()
    delays,=next(s for s in art.metadata[SOURCE]['states'] if s['name']=='overwatch')['delays']
    assert model['spriteStates']['overwatch']['delays']==delays
    for i in range(len(delays)):
        roots,trace=placed_meshes(file,standalone=True,animation='overwatch',seconds=sum(delays[:i])+.001)
        check_paint(roots[None],trace,points,art.frame(SOURCE,'overwatch',frame=i))
    report=dict(path=path,placements=checks,snapshot=snapshots,sourceDelays=delays,
                note='Housing heights and recessed shoulders are inferred. Foot positions are measured on both saved tables.')
    (out/'review.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(checks),'desk placements;',len(delays),'binary animation frames')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
