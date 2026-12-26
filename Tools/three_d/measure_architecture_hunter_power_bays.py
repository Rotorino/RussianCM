"""Measure actual same-cell structures before fitting Hunter power cabinets."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED,HULL
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    survey=json.loads((GENERATED/'architecture-hunter-power-cabinets.json').read_bytes())
    rows=survey['placements']
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    refs={p['prototype'] for r in rows for p in r['neighbors']}
    models=[]
    for f in bm.WORLD_SOURCE.glob('colony_architecture_*.yml'):
        raw=f.read_bytes()
        if not any(ref.encode() in raw for ref in refs):
            continue
        docs=list(bm.model_files(f))
        ids={m['id'] for _,group in docs for m in group if refs.intersection(m.get('sourcePrototypes',[]))}
        if ids:
            models.extend(bm.load_models(parsed_files=docs,scene_model_ids=ids))
    bound={ref for m in models for ref in m['sourcePrototypes']}
    defaults=furniture_defaults(bound&refs,catalog)
    levels=[]
    hashes={}
    for path in sorted({r['path'] for r in rows}):
        group=[r for r in rows if r['path']==path]
        peers={p['uid'] for r in group for p in r['neighbors'] if p['prototype'] in bound}
        header,records=scene.read_map(bm.ROOT/path)
        snap={u:r for u,r in records.items() if u in peers or r['prototype'].startswith(HULL)
              or {'Map','MapGrid'}.intersection(r['components'])}
        data=scene.build_scene(header,snap,catalog,models,defaults)
        data['map']['path']=path
        data['tiles']=[]
        data['instances']=[e for e in data['instances'] if e['id'] in peers and e.get('modelId')]
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
            file=out/f'{Path(path).stem}-{mode}.glb'
            file.write_bytes(raw)
            hashes[file.name]=sha256(raw).hexdigest()
            nodes,trace=placed_meshes(file)
            for r in group:
                x,y=r['position']
                sprite=survey['families'][r['prototype']]['sprite']
                dx,dy=(round(float(v)*32)/32 for v in sprite.get('offset','0,0').split(','))
                xx,yy=np.meshgrid(np.arange(3,29),np.arange(-16,16))
                points=np.c_[x+dx+(xx.ravel()-15.5)/32,-y-dy-(yy.ravel()+.5)/32]
                patches=[dict(yPixels=band,hits=[]) for band in range(-16,16)]
                for p in r['neighbors']:
                    v=p['uid']
                    if v not in nodes:
                        continue
                    nx,nh,nz=nodes[v]['translation']
                    high,_=trace(nodes[v],points-[nx,nz],highest=True)
                    low,_=trace(nodes[v],points-[nx,nz],lowest=True)
                    for patch in patches:
                        mask=np.isfinite(high)&(yy.ravel()==patch['yPixels'])
                        if mask.any():
                            groups,counts=np.unique(np.round(np.c_[low[mask]+nh,high[mask]+nh],6),axis=0,return_counts=True)
                            patch['hits'].append(dict(uid=v,sections=[[float(a),float(b),int(c)] for (a,b),c in zip(groups,counts)]))
                levels.append(dict(path=path,mode=mode,uid=r['uid'],bands=patches,
                                   missing=[p for p in r['neighbors'] if p['uid'] not in nodes]))
    assert [r|{'mode':'whole'} for r in levels if r['mode']=='region']==[r for r in levels if r['mode']=='whole']
    (out/'review.json').write_text(json.dumps(dict(placements=levels,exports=hashes),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
