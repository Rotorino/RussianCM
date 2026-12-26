"""Verify the saved crew monitors from the cabin and the hull side in both mesh modes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED, HULL
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    faces = json.loads((GENERATED/'architecture-hunter-crew-hull-faces.json').read_bytes())['placements']
    survey = json.loads((GENERATED/'architecture-hunter-crew-monitors.json').read_bytes())['placements']
    rows = {r['uid']:r for r in survey}
    art = Sources()
    screens = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_crew_hulls.yml')
    refs = {p['prototype'] for f in faces for p in rows[f['uid']]['paintedNeighborhood']}
    neighbor_files = [f for f in bm.WORLD_SOURCE.glob('colony_architecture_*.yml') if f.name!='colony_architecture_hunter_crew_hulls.yml']
    models = list(screens)
    for f in neighbor_files:
        raw = f.read_bytes()
        if not any(ref.encode() in raw for ref in refs):
            continue
        docs = list(bm.model_files(f))
        selected = {m['id'] for _,ms in docs for m in ms if refs.intersection(m.get('sourcePrototypes',[]))}
        if selected:
            models.extend(bm.load_models(parsed_files=docs,scene_model_ids=selected))
    yy,xx = np.indices((32,32))
    hashes = {}
    def save(name,raw):
        file = out/name
        file.write_bytes(raw)
        hashes[name] = sha256(raw).hexdigest()
        return file
    def rays(f):
        return np.c_[((xx-15.5)/32).ravel(),(f['centerElevation']+(15.5-yy)/32).ravel()]
    frames = 0
    for m in screens:
        f = next(f for f in faces if f['prototype']==m['referencePrototype'])
        state = f['state']
        file = save(m['id']+'.glb',bm.glb_bytes(m))
        delays = m['spriteStates'][state]['delays']
        for i,delay in enumerate(delays):
            nodes,tr = placed_meshes(file,standalone=True,animation=state if len(delays)>1 else None,
                                     seconds=sum(delays[:i])+delay/2)
            _,pixels = tr(nodes[None],rays(f),front=True,highest=True)
            _,emission = tr(nodes[None],rays(f),front=True,highest=True,unlit_only=True)
            expected = np.asarray(art.frame(m['referenceRsi'],state,0,i)).reshape(-1,4)
            opaque = expected[:,3]>0
            assert np.array_equal(expected[opaque],pixels[opaque]) and not pixels[~opaque,3].any()
            assert np.array_equal(emission[:,3]>0,opaque if not m['id'].endswith('Shaded') else np.zeros(1024,bool))
            frames += 1
    results = []
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    bound = {ref for m in models for ref in m['sourcePrototypes']}
    defaults = furniture_defaults(bound,catalog)
    for path in sorted({f['path'] for f in faces}):
        local = [f for f in faces if f['path']==path and f['mode']=='region']
        owners = {f['uid'] for f in local}
        wanted = owners|{p['uid'] for u in owners for p in rows[u]['paintedNeighborhood'] if p['prototype'] in bound}
        header,records = scene.read_map(bm.ROOT/path)
        neighborhood = {u:r for u,r in records.items() if u in wanted or r['prototype'].startswith(HULL)
                        or {'Map','MapGrid'}.intersection(r['components'])}
        data = scene.build_scene(header,neighborhood,catalog,models,defaults)
        data['map']['path'] = path
        data['tiles'] = []
        data['instances'] = [e for e in data['instances'] if e['id'] in wanted and e.get('modelId')]
        for mode in ('region','whole'):
            raw,_ = export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
            nodes,tr = placed_meshes(save(Path(path).stem+'-'+mode+'.glb',raw))
            for f in local:
                uid = f['uid']
                row = rows[uid]
                node = nodes[uid]
                host, = f['candidateHulls']
                wall = nodes[host]
                points = rays(f)
                front,pixels = tr(node,points,front=True,highest=True)
                back,_ = tr(node,points,front=True,lowest=True)
                expected = np.asarray(art.frame(row['stockSprite']['sprite'],f['state'])).reshape(-1,4)
                opaque = expected[:,3]>0
                assert np.array_equal(expected[opaque],pixels[opaque]) and not pixels[~opaque,3].any()
                delta = np.array(wall['translation'])-node['translation']
                hull,_ = tr(wall,points-delta[:2],front=True,highest=True)
                hull_back,_ = tr(wall,points-delta[:2],front=True,lowest=True)
                pad = np.isclose(back,hull+delta[2],rtol=0,atol=1e-6)&opaque
                assert pad.sum()==40 and (front[opaque]>back[opaque]).all()
                outside = opaque & (hull_back+delta[2]<back)
                assert outside.sum()==f['backed']
                solids = exported_solids(raw,{uid:node})[uid]
                findings = []
                shared = {}
                for peer in row['paintedNeighborhood']:
                    v = peer['uid']
                    if v==uid or v not in nodes:
                        continue
                    other = exported_solids(raw,{v:nodes[v]})[v]
                    overlap = np.minimum(solids[:,None,1],other[None,:,1])-np.maximum(solids[:,None,0],other[None,:,0])
                    if (overlap>1e-6).all(axis=2).any():
                        findings.append(v)
                    if uid==103474 and v==102082:
                        terminal = nodes[v]
                        relative = np.array(terminal['translation'])-node['translation']
                        near,paint = tr(terminal,points-relative[:2],front=True,highest=True)
                        far,_ = tr(terminal,points-relative[:2],front=True,lowest=True)
                        joint = np.isfinite(near)&opaque
                        assert joint.sum()==21 and np.allclose(front[joint],far[joint]+relative[2],atol=1e-6,rtol=0)
                        for i in range(9):
                            frame = np.asarray(art.frame(row['stockSprite']['sprite'],f['state'],0,i)).reshape(-1,4)
                            assert np.array_equal(frame[joint],paint[joint])
                        shared = dict(terminal=v,contactPixels=int(joint.sum()),identicalFrames=9)
                results.append(dict(path=path,mode=mode,uid=uid,host=host,padContacts=int(pad.sum()),
                                    outsideMaskedByHull=int(outside.sum()),outsidePastHull=int((opaque&~outside).sum()),
                                    solidFindings=findings,sharedBezel=shared,
                                    otherNeighbors=[p for p in row['paintedNeighborhood'] if p['uid'] not in nodes]))
    assert [r|{'mode':'whole'} for r in results if r['mode']=='region']==[r for r in results if r['mode']=='whole']
    (out/'review.json').write_text(json.dumps(dict(placements=results,exports=hashes,sourceFrames=frames),indent=2)+'\n')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
