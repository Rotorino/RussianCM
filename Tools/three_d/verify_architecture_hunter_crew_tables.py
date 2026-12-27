"""Check both table supports, the shared side housing and all 81 animation combinations."""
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
from verify_architecture_hunter_medical_pairs import top_pixels
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    survey = json.loads((GENERATED/'architecture-hunter-crew-monitors.json').read_bytes())
    rows = sorted((r for r in survey['placements'] if r['context']=='Reinforced end table in painted-center cell'),
                  key=lambda r:r['spriteOffset'][0])
    left,right = rows
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_crew_tables.yml')
    profiles = {}
    art = Sources()
    hashes = {}
    def save(name,raw):
        (out/name).write_bytes(raw)
        hashes[name] = sha256(raw).hexdigest()
        return out/name
    yy,xx = np.indices((32,32))
    xy = np.c_[(xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32]
    for model in models:
        file = save(model['id']+'.glb',bm.glb_bytes(model))
        profiles[model['id']] = []
        delays = model['spriteStates']['crew']['delays']
        for i,delay in enumerate(delays):
            ns,tr = placed_meshes(file,standalone=True,animation='crew',seconds=sum(delays[:i])+delay/2)
            image = art.frame(model['referenceRsi'],'crew',1,i)
            top,bottom,mask = top_pixels(ns[None],tr,image)
            _,lit = tr(ns[None],xy,highest=True,unlit_only=True)
            assert np.array_equal(lit[:,3]>0,mask.ravel() if not model['id'].endswith('Shaded') else np.zeros(1024,bool))
            profiles[model['id']].append((top,bottom,mask))
    for model in ['CMU3DHunterCrewTableLeft','CMU3DHunterCrewTableRight']:
        for a,b in zip(profiles[model],profiles[model+'Shaded']):
            assert all(np.array_equal(v,w) for v,w in zip(a,b))
    gaps = []
    for top,_,mask in profiles['CMU3DHunterCrewTableLeft']:
        for _,bottom,other in profiles['CMU3DHunterCrewTableRight']:
            common = mask[:,24:] & other[:,:8]
            assert int(common.sum())==62
            gap = bottom[:,:8][common]-top[:,24:][common]
            assert np.allclose(gap,0,atol=1e-6)
            gaps.append(round(float(np.max(np.abs(gap))),6))
    refs = {p['prototype'] for r in rows for p in r['paintedNeighborhood']}
    for family in ('walls','hunter_chairs','hunter_glazing','hunter_tables'):
        files = list(bm.model_files(bm.WORLD_SOURCE/f'colony_architecture_{family}.yml'))
        models += bm.load_models(parsed_files=files,scene_model_ids={m['id'] for _,ms in files for m in ms
                                 if refs.intersection(m.get('sourcePrototypes',[]))})
    bound = {ref for m in models for ref in m['sourcePrototypes']}
    inventory = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    defaults = furniture_defaults(bound & refs,inventory)
    path = left['path']
    ids = {p['uid'] for r in rows for p in r['paintedNeighborhood'] if p['prototype'] in bound}
    header,records = scene.read_map(bm.ROOT/path)
    snapshot = {u:r for u,r in records.items() if u in ids or r['prototype'].startswith(HULL)
                or {'Map','MapGrid'}.intersection(r['components'])}
    data = scene.build_scene(header,snapshot,inventory,models,defaults)
    data['map']['path'] = path
    data['tiles'] = []
    for owner in rows:
        e, = [e for e in data['instances'] if e['id']==owner['uid']]
        assert e.get('modelId'),(e['prototype'],e.get('unsupportedState'))
    data['instances'] = [e for e in data['instances'] if e['id'] in ids and e.get('modelId')]
    checks = []
    for mode in ('region','whole'):
        raw,_ = export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
        nodes,trace = placed_meshes(save(f'huntership-{mode}.glb',raw))
        for r in rows:
            n = nodes[r['uid']]
            x,h,z = n['translation']
            assert np.isclose(h,.862,atol=1e-6)
            desired = np.array(r['position'])+np.rint(np.array(r['spriteOffset'])*32)/32
            assert np.allclose([x,-z],desired,rtol=0,atol=1e-6)
            top,bottom,mask = top_pixels(n,trace,art.frame(r['stockSprite']['sprite'],'crew',1))
            foot = np.isclose(bottom.ravel(),0,atol=1e-6)
            support = {}
            for p in r['paintedNeighborhood']:
                if p['uid'] not in nodes:
                    continue
                peer = nodes[p['uid']]
                nx,nh,nz = peer['translation']
                points = xy+[x-nx,z-nz]
                high,_ = trace(peer,points,highest=True)
                low,_ = trace(peer,points,lowest=True)
                overlap = np.minimum(top.ravel()+h,high+nh)-np.maximum(bottom.ravel()+h,low+nh)
                assert not (overlap>1e-6).any(),(r['uid'],p['uid'],float(overlap.max()))
                if p['prototype'].startswith('CMUHunterShipPlacedTable'):
                    contacts = foot & np.isclose(h-high-nh,.002,atol=1e-6)
                    if contacts.any():
                        support[p['uid']] = int(contacts.sum())
            assert list(support.values())==[int(foot.sum())] and foot.sum()==84
            checks.append(dict(path=path,mode=mode,uid=r['uid'],model=n['extras']['modelId'],
                               support=support,height=h,paintedPixels=int(mask.sum()),
                               otherNeighbors=[p for p in r['paintedNeighborhood'] if p['uid'] not in nodes]))
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    (out/'review.json').write_text(json.dumps(dict(placements=checks,exports=hashes,sourceFrames=36,
        sharedPixels=62,pairedFrames=len(gaps),maximumCouplingGap=max(gaps)),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
