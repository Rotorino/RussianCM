"""Trace each saved offset bed's bearing surfaces against its raised platform and room."""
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
    survey = json.loads((GENERATED/'architecture-hunter-medical-assemblies.json').read_bytes())
    rows = [r for r in survey['placements'] if 'CMBedAbedSouthOffset' in r['prototype']]
    path, = {r['path'] for r in rows}
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_offset_beds.yml')
    base = {ref:m for m in models for ref in m['sourcePrototypes']}
    refs = {p['prototype'] for r in rows for p in r['neighbors']}
    hashes = {}
    def save(name,raw):
        (out/name).write_bytes(raw)
        hashes[name] = sha256(raw).hexdigest()
        return out/name
    for m in models:
        save(m['id']+'.glb',bm.glb_bytes(m))
    families = ['colony_architecture_'+s for s in ('walls','hunter_deck','hunter_gallery_shields','hunter_gallery_trophies',
                'hunter_tables','hunter_glazing','hunter_screen_groups','hunter_rack','hunter_shelf_equipment')]
    families.append('planet_hunter_pelts')
    for family in families:
        files = list(bm.model_files(bm.WORLD_SOURCE/(family+'.yml')))
        models += bm.load_models(parsed_files=files,scene_model_ids={m['id'] for _,ms in files for m in ms if refs.intersection(m.get('sourcePrototypes',[]))})
    inventory = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    visible = {p['id'] for p in inventory['prototypes'] if p.get('classification')=='visual'}
    bound = {ref for m in models for ref in m['sourcePrototypes']}
    defaults = furniture_defaults((refs | base.keys()) & bound,inventory)
    wanted = {r['uid'] for r in rows}|{p['uid'] for r in rows for p in r['neighbors'] if p['prototype'] in bound}
    header,records = scene.read_map(bm.ROOT/path)
    snapshot = {uid:r for uid,r in records.items() if uid in wanted or r['prototype'].startswith(HULL)
                or {'Map','MapGrid'}.intersection(r['components'])}
    data = scene.build_scene(header,snapshot,inventory,models,defaults)
    data['map']['path'] = path
    data['tiles'] = []
    data['instances'] = [e for e in data['instances'] if e['id'] in wanted and e.get('modelId')]
    art = Sources()
    yy,xx = np.indices((32,32))
    xy = np.c_[(xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32]
    checks = []
    for mode in ('region','whole'):
        raw,_ = export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
        file = save(f'huntership-{mode}.glb',raw)
        nodes,trace = placed_meshes(file)
        for r in rows:
            uid = r['uid']
            n = nodes[uid]
            m = base[r['prototype']]
            image = art.frame(m['referenceRsi'],m['referenceState'])
            top,bottom,mask = top_pixels(n,trace,image)
            x,h,z = n['translation']
            assert h==0 and np.allclose([x,-z],np.array(r['position'])+scene.finite_vector(m['groundOffset']))
            supports = {}
            findings = []
            for peer in r['neighbors']:
                if peer['uid'] not in nodes:
                    continue
                other = nodes[peer['uid']]
                ox,oh,oz = other['translation']
                points = xy+[x-ox,z-oz]
                high,_ = trace(other,points,highest=True)
                low,_ = trace(other,points,lowest=True)
                contacts = mask.ravel()&np.isclose(bottom.ravel()+h,high+oh,rtol=0,atol=1e-6)
                if contacts.any():
                    supports[peer['uid']] = int(contacts.sum())
                overlap = np.minimum(top.ravel()+h,high+oh)-np.maximum(bottom.ravel()+h,low+oh)
                if (overlap>1e-6).any():
                    findings.append(dict(uid=peer['uid'],prototype=peer['prototype'],samples=int((overlap>1e-6).sum()),
                                         maxDepth=round(float(overlap.max()),6)))
            deck, = [p for p in r['neighbors'] if p['uid'] in supports and p['prototype'].endswith('HunterTile6North')]
            fitted = deck['delta']==[0,0]
            assert n['extras']['modelId']==m['id']+('RaisedDeck' if fitted else '')
            floor = int((mask&np.isclose(bottom,0,atol=1e-6)).sum())
            assert floor==(0 if fitted else 92)
            if fitted:
                assert supports[deck['uid']]==92
            checks.append(dict(uid=uid,path=path,mode=mode,model=n['extras']['modelId'],floorSamples=floor,
                               deckContacts=supports,envelopeFindings=findings,
                               otherVisualNeighbors=[p for p in r['neighbors'] if p['uid'] not in nodes and p['prototype'] in visible]))
    (out/'review.json').write_text(json.dumps(dict(placements=checks,exports=hashes),indent=2)+'\n')
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    print(len(checks),'placed offset bed checks')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
