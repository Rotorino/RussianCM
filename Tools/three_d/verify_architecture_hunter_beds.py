"""Check the 13 dressed Hunter beds against actual saved placements in both mesh exports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED, HULL
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_medical_pairs import top_pixels
from verify_architecture_hunter_shelf_equipment import verify_surface_tint
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out, furnished):
    out.mkdir(parents=True, exist_ok=True)
    survey = json.loads((GENERATED/'architecture-hunter-medical-assemblies.json').read_bytes())
    linen = survey['bedLinen']
    beds = {r['uid']: r for r in survey['placements']}
    models = bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_beds.yml')
    by_ref = {m['referencePrototype']: m for m in models}
    inventory = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    art = Sources()
    hashes = {}
    def save(name, raw):
        (out/name).write_bytes(raw)
        hashes[name] = sha256(raw).hexdigest()
        return out/name
    for m in models:
        save(m['id']+'.glb',bm.glb_bytes(m))
    refs = {p['prototype'] for r in linen for p in beds[r['bed']]['neighbors']}
    families = ['colony_architecture_walls','colony_architecture_hunter_deck']
    if furnished:
        families.extend('colony_architecture_hunter_'+s for s in ('chairs','gallery_shields',
                        'gallery_trophies','glazing','rack','shelf_equipment','tables','wall_screens'))
        families.append('planet_hunter_pelts')
    for family in families:
        files = list(bm.model_files(bm.WORLD_SOURCE/(family+'.yml')))
        models += bm.load_models(parsed_files=files,scene_model_ids={m['id'] for _,ms in files for m in ms
                                 if refs.intersection(m.get('sourcePrototypes',[]))})
    bound = {ref for m in models for ref in m['sourcePrototypes']}
    defaults = furniture_defaults(bound & (refs | by_ref.keys()), inventory)
    yy,xx = np.indices((32,32))
    xy = np.c_[(xx.ravel()-15.5)/32,(yy.ravel()-15.5)/32]
    rows = []
    for path in sorted({r['path'] for r in linen}):
        local = [r for r in linen if r['path']==path]
        wanted = {uid for r in local for uid in (r['sheet'],r['bed'])}
        wanted.update(p['uid'] for r in local for p in beds[r['bed']]['neighbors'] if p['prototype'] in bound)
        header,records = scene.read_map(bm.ROOT/path)
        snapshot = {u:r for u,r in records.items() if u in wanted or r['prototype'].startswith(HULL)
                    or {'Map','MapGrid'}.intersection(r['components'])}
        data = scene.build_scene(header,snapshot,inventory,models,defaults)
        data['tiles'] = []
        data['map']['path'] = path
        data['instances'] = [e for e in data['instances'] if e['id'] in wanted]
        admitted = {e['id'] for e in data['instances'] if e.get('modelId')}
        assert {uid for r in local for uid in (r['bed'],r['sheet'])}.issubset(admitted)
        data['instances'] = [e for e in data['instances'] if e['id'] in admitted]
        for mode in ('region','whole'):
            raw,_ = export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
            file = save(f'{Path(path).stem}-{mode}.glb',raw)
            nodes,trace = placed_meshes(file)
            assert set(nodes)==admitted
            size, = struct.unpack_from('<I',raw,12)
            doc = json.loads(raw[20:20+size])
            for r in local:
                bed,sheet = nodes[r['bed']],nodes[r['sheet']]
                for n in (bed,sheet):
                    assert np.allclose(n.get('rotation',[0,0,0,1]),[0,0,0,1])
                    m = by_ref[records[n['extras']['savedUid']]['prototype']]
                    image = art.frame(m['referenceRsi'],m['referenceState'],m['referenceDirection'])
                    top_pixels(n,trace,image)
                verify_surface_tint(doc,sheet,r['sheetSprite']['layers'][0]['color'])
                sx,sh,sz = sheet['translation']
                bx,bh,bz = bed['translation']
                top,_ = trace(bed,xy+[sx-bx,sz-bz],highest=True)
                bottom,c = trace(sheet,xy,lowest=True)
                hit = np.isfinite(top)&(c[:,3]>0)
                gaps = bottom[hit]+sh-top[hit]-bh
                assert hit.sum()==r['sharedPaintedPixels'] and np.allclose(gaps,.002,atol=1e-6)
                neighbors = []
                coverings = []
                underside,_ = trace(bed,xy,lowest=True)
                for other in beds[r['bed']]['neighbors']:
                    if other['uid'] not in nodes or other['uid']==r['sheet']:
                        continue
                    node = nodes[other['uid']]
                    nx,nh,nz = node['translation']
                    for uid,owner in ((r['bed'],bed),(r['sheet'],sheet)):
                        x,h,z = owner['translation']
                        ob,_ = trace(owner,xy,lowest=True)
                        ot,_ = trace(owner,xy,highest=True)
                        lo,_ = trace(node,xy+[x-nx,z-nz],lowest=True)
                        hi,_ = trace(node,xy+[x-nx,z-nz],highest=True)
                        overlap = np.minimum(ot+h,hi+nh)-np.maximum(ob+h,lo+nh)
                        if owner is bed and 'TigerRug' in other['prototype']:
                            painted = np.isfinite(ob)&np.isfinite(hi)
                            if painted.any():
                                coverings.append(dict(uid=other['uid'],sharedSamples=int(painted.sum()),
                                    minimumBedClearance=round(float((ob[painted]+h-hi[painted]-nh).min()),6)))
                        if (overlap>1e-6).any():
                            neighbors.append(dict(owner=uid,peer=other['uid'],potentialOverlapPixels=int((overlap>1e-6).sum())))
                rows.append(dict(path=path,mode=mode,bed=r['bed'],sheet=r['sheet'],supportedPixels=int(hit.sum()),
                                 unsupportedPixels=r['sheetPixelsOutsideBed'],sheetHeight=sh,bedHeight=bh,
                                 neighboringEnvelopeFindings=neighbors,
                                 floorBearingSamples=int(np.isclose(underside+bh,0,atol=1e-6).sum()),
                                 floorCoverings=coverings,
                                 checkedNeighbors=[p for p in beds[r['bed']]['neighbors'] if p['uid'] in nodes and p['uid']!=r['sheet']],
                                 otherNeighbors=[p for p in beds[r['bed']]['neighbors'] if p['uid'] not in nodes]))
    assert [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
    (out/'review.json').write_text(json.dumps(dict(placements=rows,exports=hashes),indent=2)+'\n')
    print(len(rows),'placed bed and linen checks')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--furnished',action='store_true')
    args = parser.parse_args()
    main(args.out,args.furnished)
