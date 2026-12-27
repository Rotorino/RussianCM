"""Measure occupied and empty Hunter chamber envelopes against the saved hull and deck."""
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


def main(out, furnished):
    out.mkdir(exist_ok=True,parents=True)
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_hypersleep.yml')
    by_ref = {m['referencePrototype']:m for m in models}
    survey = json.loads((GENERATED/'architecture-hunter-medical-assemblies.json').read_bytes())
    rows = [r for r in survey['placements'] if r['prototype'] in by_ref]
    inventory = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    visible = {p['id'] for p in inventory['prototypes'] if p.get('classification')=='visual'}
    peers = {p['prototype'] for r in rows for p in r['neighbors']}
    families = ['colony_architecture_walls','colony_architecture_hunter_deck']
    if furnished:
        families.extend('colony_architecture_hunter_'+name for name in ('gallery_shields','gallery_trophies',
                        'glazing','rack','screen_groups','shelf_equipment','shutters','tables'))
        families.extend(('colony_architecture_layered_airlocks_hunter','planet_environment_props','planet_hunter_pelts'))
    for family in families:
        files = list(bm.model_files(bm.WORLD_SOURCE/(family+'.yml')))
        models += bm.load_models(parsed_files=files,scene_model_ids={m['id'] for _,ms in files for m in ms
                                 if peers.intersection(m.get('sourcePrototypes',[]))})
    bound = {ref for m in models for ref in m['sourcePrototypes']}
    defaults = furniture_defaults(bound & (peers|by_ref.keys()),inventory)
    art = Sources()
    hashes = {}
    def save(name,raw):
        (out/name).write_bytes(raw)
        hashes[name] = sha256(raw).hexdigest()
        return out/name
    profiles = {}
    for ref,m in by_ref.items():
        file = save(m['id']+'.glb',bm.glb_bytes(m))
        profiles[ref] = []
        for state,pose in m['spriteStates'].items():
            for i,delay in enumerate(pose['delays']):
                if len(pose['frames'])==1:
                    nodes,trace = placed_meshes(file,standalone=True,scene_name=state)
                else:
                    nodes,trace = placed_meshes(file,standalone=True,animation=state,seconds=sum(pose['delays'][:i])+delay/2)
                image = art.frame(m['referenceRsi'],state,m['referenceDirection'],i)
                top,bottom,mask = top_pixels(nodes[None],trace,image)
                profiles[ref].append((state,i,top.ravel(),bottom.ravel(),mask.ravel()))
    yy,xx = np.indices((32,32))
    xy = np.c_[(xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32]
    evidence = []
    for path in sorted({r['path'] for r in rows}):
        group = [r for r in rows if r['path']==path]
        wanted = {r['uid'] for r in group}|{p['uid'] for r in group for p in r['neighbors'] if p['prototype'] in bound}
        header,records = scene.read_map(bm.ROOT/path)
        snapshot = {uid:r for uid,r in records.items() if uid in wanted or r['prototype'].startswith(HULL)
                    or {'Map','MapGrid'}.intersection(r['components'])}
        data = scene.build_scene(header,snapshot,inventory,models,defaults)
        data['tiles'] = []
        data['map']['path'] = path
        data['instances'] = [e for e in data['instances'] if e['id'] in wanted and e.get('modelId')]
        admitted = {e['id'] for e in data['instances']}
        assert {r['uid'] for r in group}.issubset(admitted)
        for mode in ('region','whole'):
            raw,_ = export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
            file = save(f'{Path(path).stem}-{mode}.glb',raw)
            nodes,trace = placed_meshes(file)
            assert set(nodes)==admitted
            for r in group:
                uid,ref = r['uid'],r['prototype']
                m,node = by_ref[ref],nodes[uid]
                x,height,z = node['translation']
                assert np.allclose([x,-z],r['position']) and np.allclose(node.get('rotation',[0,0,0,1]),[0,0,0,1])
                image = art.frame(m['referenceRsi'],m['referenceState'],m['referenceDirection'])
                top_pixels(node,trace,image)
                frames = []
                peer_profiles = {}
                for p in r['neighbors']:
                    if p['uid'] not in nodes:
                        continue
                    peer = nodes[p['uid']]
                    nx,nh,nz = peer['translation']
                    points = xy+[x-nx,z-nz]
                    lo,_ = trace(peer,points,lowest=True)
                    hi,_ = trace(peer,points,highest=True)
                    peer_profiles[p['uid']] = lo+nh,hi+nh
                for state,i,top,bottom,mask in profiles[ref]:
                    overlaps = {}
                    supports = {}
                    for other,(lo,hi) in peer_profiles.items():
                        depth = np.minimum(top+height,hi)-np.maximum(bottom+height,lo)
                        hit = mask&(depth>1e-6)
                        if hit.any():
                            overlaps[other] = dict(samples=int(hit.sum()),maxDepth=round(float(depth[hit].max()),6))
                        touching = mask&np.isclose(bottom+height,hi,atol=1e-6,rtol=0)
                        if touching.any():
                            supports[other] = int(touching.sum())
                    frames.append(dict(state=state,frame=i,overlappingEnvelopes=overlaps,supportContacts=supports,
                                       floorContacts=int((mask&np.isclose(bottom+height,0,atol=1e-6)).sum())))
                evidence.append(dict(path=path,uid=uid,mode=mode,model=m['id'],frames=frames,
                                     otherVisualNeighbors=[p for p in r['neighbors'] if p['uid'] not in nodes and p['prototype'] in visible]))
    (out/'review.json').write_text(json.dumps(dict(placements=evidence,exports=hashes),indent=2)+'\n')
    assert [r|{'mode':'whole'} for r in evidence if r['mode']=='region']==[r for r in evidence if r['mode']=='whole']
    print(len(evidence),'placed chambers;',sum(len(r['frames']) for r in evidence),'placed frames')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--furnished',action='store_true')
    args = parser.parse_args()
    main(args.out,args.furnished)
