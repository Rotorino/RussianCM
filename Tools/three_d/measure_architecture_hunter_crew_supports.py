"""Measure the source footprint against the saved table halves and hulls of the five crew monitors."""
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
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    rows = json.loads((GENERATED/'architecture-hunter-crew-monitors.json').read_bytes())['placements']
    refs = {p['prototype'] for r in rows for p in r['paintedNeighborhood']}
    models = []
    for family in ('hunter_tables','walls','hunter_hypersleep'):
        files = list(bm.model_files(bm.WORLD_SOURCE/f'colony_architecture_{family}.yml'))
        models += bm.load_models(parsed_files=files,scene_model_ids={m['id'] for _,ms in files for m in ms
                                 if refs.intersection(m.get('sourcePrototypes',[]))})
    bound = {ref for m in models for ref in m['sourcePrototypes']}
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    defaults = furniture_defaults(bound & refs,catalog)
    art = Sources()
    evidence,hashes = [],{}
    table_frames = {}
    for path in sorted({r['path'] for r in rows}):
        local = [r for r in rows if r['path']==path]
        wanted = {p['uid'] for r in local for p in r['paintedNeighborhood'] if p['prototype'] in bound}
        header,records = scene.read_map(bm.ROOT/path)
        snapshot = {u:r for u,r in records.items() if u in wanted or r['prototype'].startswith(HULL)
                    or {'Map','MapGrid'}.intersection(r['components'])}
        data = scene.build_scene(header,snapshot,catalog,models,defaults)
        data['tiles'] = []
        data['map']['path'] = path
        data['instances'] = [e for e in data['instances'] if e['id'] in wanted and e.get('modelId')]
        for mode in ('region','whole'):
            raw,_ = export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
            file = out/(Path(path).stem+'-'+mode+'.glb')
            file.write_bytes(raw)
            hashes[file.name] = sha256(raw).hexdigest()
            nodes,trace = placed_meshes(file)
            for r in local:
                s = r['stockSprite']
                state = s['layers'][0]['state']
                direction = ['South','North','East','West'].index(s['overrideDir'])
                src = s['sprite']
                art.frame(src,state,direction)
                meta = next(v for v in art.metadata[src]['states'] if v['name']==state)
                frames = [np.asarray(art.frame(src,state,direction,i)) for i in range(len(meta.get('delays',[[1]]*4)[direction]))]
                masks = [f[:,:,3]>0 for f in frames]
                assert all(np.array_equal(mask,masks[0]) for mask in masks)
                assert all(np.all(f[:,:,3][masks[0]]==255) for f in frames)
                y,x = np.where(masks[0])
                px,py = np.array(r['position'])+r['spriteOffset']
                xy = np.c_[px+(x-15.5)/32,-py+(y-15.5)/32]
                if mode=='region' and r['context']=='Reinforced end table in painted-center cell':
                    world = [tuple(v) for v in np.rint(xy*32-.5).astype(int)]
                    table_frames[r['uid']] = [dict(zip(world,map(tuple,f[y,x]))) for f in frames]
                contact = []
                for peer in r['paintedNeighborhood']:
                    if peer['uid'] not in nodes:
                        continue
                    node = nodes[peer['uid']]
                    nx,nh,nz = node['translation']
                    high,_ = trace(node,xy-[nx,nz],highest=True)
                    hit = np.isfinite(high)
                    if hit.any():
                        values,counts = np.unique(np.round(high[hit]+nh,6),return_counts=True)
                        contact.append(dict(uid=peer['uid'],prototype=peer['prototype'],paintedPixels=int(hit.sum()),
                                            topHeights={str(v):int(n) for v,n in zip(values,counts)}))
                evidence.append(dict(path=path,mode=mode,uid=r['uid'],direction=direction,sourceFrames=len(frames),
                                     paintedPixels=len(x),neighborsUnderPaint=contact))
    assert [r|{'mode':'whole'} for r in evidence if r['mode']=='region']==[r for r in evidence if r['mode']=='whole']
    (a,first),(b,second) = sorted(table_frames.items())
    common = first[0].keys() & second[0].keys()
    differences = {sum(f[pos]!=g[pos] for pos in common) for f in first for g in second}
    assert len(common)==62 and differences=={0}
    pair = dict(uids=[a,b],sharedPixels=len(common),framePairs=len(first)*len(second),differingSharedPixels=0,
                note='The two saved pivots coincide. Their painted centers are 24 pixels apart.')
    (out/'review.json').write_text(json.dumps(dict(placements=evidence,exports=hashes,tablePair=pair),indent=2)+'\n')
    print(len(evidence),'monitor footprint checks')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
