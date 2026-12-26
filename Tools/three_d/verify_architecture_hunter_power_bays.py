"""Check 12 exposed terminals and both offset Hunter power cabinets with their saved neighbors."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import floor
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED,HULL
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_medical_pairs import top_pixels
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import furniture_defaults


def stripe_arrow_order(out):
    yy, xx = np.indices((32, 32))
    points = np.c_[((xx - 15.5) / 32).ravel(), ((yy - 15.5) / 32).ravel()]
    probes = []
    for mode in ('region', 'whole'):
        nodes, trace = placed_meshes(out / f'huntership-{mode}.glb')
        for terminal, arrow in ((201997, 203976), (201998, 203977)):
            term_pos = np.array(nodes[terminal]['translation'])
            arrow_pos = np.array(nodes[arrow]['translation'])
            term_height, term_color = trace(nodes[terminal], points, highest=True)
            arrow_height, arrow_color = trace(nodes[arrow], points + (term_pos - arrow_pos)[[0, 2]], highest=True)
            shared = (term_color[:, 3] > 0) & (arrow_color[:, 3] > 0)
            reversed_depth = shared & (term_height + term_pos[1] > arrow_height + arrow_pos[1] + 1e-6)
            probes.append(dict(mode=mode, terminal=terminal, arrow=arrow, sharedPaint=int(shared.sum()),
                               terminalAboveArrow=int(reversed_depth.sum()),
                               differingColors=int((reversed_depth & (term_color != arrow_color).any(axis=1)).sum())))
    assert [v | {'mode': 'whole'} for v in probes[:2]] == probes[2:]
    return dict(expected='HighFloorObjects unshaded stripes_arrow above FloorObjects terminal at shared painted pixels.', probes=probes)


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    power=json.loads((GENERATED/'architecture-hunter-power-cabinets.json').read_bytes())
    cable=json.loads((GENERATED/'architecture-hunter-power-sources.json').read_bytes())
    inventory=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    rows=[*cable['cables'],*(r for r in power['placements'] if 'Offset' in r['prototype'])]
    saves={}
    for path in sorted({r['path'] for r in rows}):
        header,records=scene.read_map(bm.ROOT/path)
        saves[path]=header,records
        cells=defaultdict(list)
        for uid,r in records.items():
            t=r['components'].get('Transform',{})
            if 'parent' in t:
                x,y=scene.finite_vector(t.get('pos','0,0'))
                cells[t['parent'],floor(x),floor(y)].append((uid,r['prototype']))
        for r in rows:
            if r['path']!=path:
                continue
            t=records[r['uid']]['components']['Transform']
            x,y=scene.finite_vector(t['pos'])
            r['near']={u:ref for ix in range(floor(x)-1,floor(x)+2) for iy in range(floor(y)-1,floor(y)+2)
                       for u,ref in cells[t['parent'],ix,iy] if u!=r['uid']}
    own_file=bm.WORLD_SOURCE/'colony_architecture_hunter_power_bays.yml'
    own=bm.load_models(own_file)
    refs={ref for r in rows for ref in r['near'].values()}
    models=list(own)
    models.extend(bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_power_arrows.yml'))
    for f in bm.WORLD_SOURCE.glob('colony_architecture_*.yml'):
        if f==own_file:
            continue
        raw=f.read_bytes()
        if not any(ref.encode() in raw for ref in refs):
            continue
        docs=list(bm.model_files(f))
        ids={m['id'] for _,group in docs for m in group if refs.intersection(m.get('sourcePrototypes',[]))}
        if ids:
            models.extend(bm.load_models(parsed_files=docs,scene_model_ids=ids))
    bindings={ref:m for m in models for ref in m['sourcePrototypes']}
    defaults=furniture_defaults((refs|{r['prototype'] for r in rows})&bindings.keys(),inventory)
    art=Sources()
    hashes={}
    def save(name,data):
        f=out/name
        f.write_bytes(data)
        hashes[name]=sha256(data).hexdigest()
        return f
    for m in own:
        save(m['id']+'.glb',bm.glb_bytes(m))
    results=[]
    py,px=np.indices((32,32))
    for path,(header,records) in saves.items():
        group=[r for r in rows if r['path']==path]
        targets={r['uid'] for r in group}
        wanted=targets|{u for r in group for u,ref in r['near'].items() if ref in bindings}
        snap={u:r for u,r in records.items() if u in wanted or r['prototype'].startswith(HULL)
              or {'Map','MapGrid'}.intersection(r['components'])}
        data=scene.build_scene(header,snap,inventory,models,defaults)
        data['map']['path']=path
        data['tiles']=[]
        data['instances']=[e for e in data['instances'] if e['id'] in wanted and e.get('modelId')]
        assert targets<={e['id'] for e in data['instances']},targets-{e['id'] for e in data['instances']}
        if path.endswith('/huntership.yml'):
            arrows={203976,203977}
            fitted={e['id']:e['modelId'] for e in data['instances'] if e['id'] in arrows}
            assert set(fitted)==arrows and all(m.endswith('OnSocket') for m in fitted.values())
            without=scene.build_scene(header,{u:r for u,r in snap.items() if u not in (201997,201998)},inventory,models,defaults)
            assert {e['id']:e['modelId']+'OnSocket' for e in without['instances'] if e['id'] in arrows}==fitted
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
            nodes,tr=placed_meshes(save(f'{Path(path).stem}-{mode}.glb',raw))
            for r in group:
                uid=r['uid']
                n=nodes[uid]
                m=bindings[r['prototype']]
                src=art.frame(m['referenceRsi'],m['referenceState'],m['referenceDirection'])
                x,h,z=n['translation']
                assert h==0
                orig=scene.finite_vector(records[uid]['components']['Transform']['pos'])
                dx,dy=scene.finite_vector(m['groundOffset'])
                assert np.allclose([x,-z],np.array(orig)+[dx,dy],atol=1e-6,rtol=0)
                if m['referenceState']=='term':
                    _,_,mask=top_pixels(n,tr,src)
                else:
                    expected=np.asarray(src)
                    mask=expected[:,:,3]>0
                    vertical=(32-py-.5)/20+.057*np.maximum((py+.5-29)/3,0)*((px>=6)&(px<26))
                    points=np.c_[(px.ravel()-15.5)/32,vertical.ravel()]
                    _,paint=tr(n,points,front=True,highest=True)
                    assert np.array_equal(paint.reshape(32,32,4)[mask],expected[mask])
                a=exported_solids(raw,{uid:n})[uid]
                assert np.isclose(a[:,0,1].min(),0,atol=1e-6)
                contacts=[]
                for peer,ref in r['near'].items():
                    if peer not in nodes:
                        continue
                    b=exported_solids(raw,{peer:nodes[peer]})[peer]
                    overlaps=np.minimum(a[:,None,1],b[None,:,1])-np.maximum(a[:,None,0],b[None,:,0])
                    hit=(overlaps>1e-6).all(axis=2)
                    if hit.any():
                        contacts.append(dict(uid=peer,prototype=ref,overlappingCuboids=int(hit.sum())))
                clearance=None
                if uid in (202115,202116):
                    terminal={202115:201999,202116:202000}[uid]
                    b=exported_solids(raw,{terminal:nodes[terminal]})[terminal]
                    spans=np.minimum(a[:,None,1],b[None,:,1])-np.maximum(a[:,None,0],b[None,:,0])
                    shared=(spans[:,:,0]>1e-6)&(spans[:,:,2]>1e-6)
                    clearance=round(float((a[:,None,0,1]-b[None,:,1,1])[shared].min()),6)
                    assert clearance>=.00499
                results.append(dict(path=path,uid=uid,mode=mode,prototype=r['prototype'],model=m['id'],painted=int(mask.sum()),
                                    terminalClearance=clearance,solidFindings=contacts,otherNeighbors={u:ref for u,ref in r['near'].items() if u not in nodes}))
    assert [r|{'mode':'whole'} for r in results if r['mode']=='region']==[r for r in results if r['mode']=='whole']
    order=stripe_arrow_order(out)
    assert all(p['sharedPaint']==15 and p['terminalAboveArrow']==0 for p in order['probes'])
    assert all(not r['solidFindings'] for r in results if r['uid'] in (201997,201998))
    (out/'review.json').write_text(json.dumps(dict(placements=results,exports=hashes,stripeArrowOrder=order),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
