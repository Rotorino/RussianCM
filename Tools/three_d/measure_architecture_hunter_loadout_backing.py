"""Measure the saved rear hull and deck geometry for the five Hunter loadout banks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED,HULL
from architecture_hunter_loadout_banks import SOURCE
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    banks=json.loads((GENERATED/'architecture-hunter-loadout-banks.json').read_bytes())['banks']
    sections=[s|{'path':b['path']} for b in banks for s in b['sections']]
    refs={r['prototype'] for s in sections for r in s['pivotCell']+s['rearCell']}
    refs.discard('CMUHunterShipRedGlowFloorLight')  # PointLight owner removes Sprite.
    models=[]
    for family in ('hunter_deck','walls'):
        files=list(bm.model_files(bm.WORLD_SOURCE/('colony_architecture_'+family+'.yml')))
        models+=bm.load_models(parsed_files=files,scene_model_ids={m['id'] for _,rows in files for m in rows
                                                                  if refs.intersection(m.get('sourcePrototypes',[]))})
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    defs=furniture_defaults(refs,catalog)
    art=Sources()
    checks=[]
    hashes={}
    for path in sorted({s['path'] for s in sections}):
        selected=[s for s in sections if s['path']==path]
        ids={r['uid'] for s in selected for r in s['rearCell']+s['pivotCell'] if r['prototype'] in refs}
        header,records=scene.read_map(bm.ROOT/path)
        snapshot={u:r for u,r in records.items() if u in ids or r['prototype'].startswith(HULL)
                  or {'Map','MapGrid'}.intersection(r['components'])}
        data=scene.build_scene(header,snapshot,catalog,models,defs)
        data['tiles']=[]
        data['map']['path']=path
        data['instances']=[e for e in data['instances'] if e['id'] in ids]
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
            file=out/f'{Path(path).stem}-{mode}.glb'
            file.write_bytes(raw)
            hashes[file.name]=sha256(raw).hexdigest()
            nodes,trace=placed_meshes(file)
            assert nodes.keys()==ids
            for s in selected:
                x,y=s['position']
                yy,xx=np.where(np.asarray(art.frame(SOURCE,s['state']))[:,:,3]>0)
                wall,=s['rearCell']
                node=nodes[wall['uid']]
                wx,wh,wz=node['translation']
                front,_=trace(node,np.c_[x+(xx-15.5)/32-wx,(yy.max()+.5-yy)/32-wh],front=True,highest=True)
                hit=np.isfinite(front)
                depths,counts=np.unique(np.round(-wz-front[hit]-y,6),return_counts=True)
                deck={}
                for peer in s['pivotCell']:
                    if peer['uid'] not in nodes:
                        continue
                    other=nodes[peer['uid']]
                    dx,h,dz=other['translation']
                    py,px=np.indices((32,32))
                    rays=np.c_[x+(px.ravel()-15.5)/32-dx,-y+(py.ravel()-15.5)/32-dz]
                    top,_=trace(other,rays,highest=True)
                    levels,pixels=np.unique(np.round(top[np.isfinite(top)]+h,6),return_counts=True)
                    deck[peer['uid']]=dict(zip(map(str,levels),map(int,pixels)))
                checks.append(dict(path=path,mode=mode,uid=s['uid'],wall=wall['uid'],painted=len(xx),backed=int(hit.sum()),
                                   rearDepthFromPivot=dict(zip(map(str,depths),map(int,counts))),pivotDeck=deck))
    assert [s|{'mode':'whole'} for s in checks if s['mode']=='region']==[s for s in checks if s['mode']=='whole']
    report=dict(placements=checks,snapshot=hashes,
                note='For the backing survey only, the bottom painted edge sits at zero elevation and source rows span 1/32 tile each. Deck heights are sampled on the 32 by 32 grid around each saved pivot.')
    (out/'review.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(checks),'backing checks')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
