"""Sample the modeled deck below ten saved Hunter coffin stands, including surrounding tiles."""
from pathlib import Path
from itertools import groupby
import argparse,json
import numpy as np

import build_models as bm
import inventory,scene
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from architecture_hunter_gallery_inventory import GENERATED

P='CMUHunterShipPlacedCMUYautjaStructureSarcophagusAncientCoffin'
MAP='Content.CMU/Resources/Maps/CMU14/Ships/HunterShip/huntership_lower.yml'
DIRECTIONS={'South':0,'North':1,'East':2,'West':3}


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    refs={r['id']:r for r in catalog['prototypes']}
    header,records=scene.read_map(bm.ROOT/MAP)
    def position(r):
        return np.asarray(scene.finite_vector(r['components']['Transform']['pos']))
    coffins={u:r for u,r in records.items() if r['prototype'].startswith(P)}
    bases={u:r for u,r in coffins.items() if 'CoffinBase' in r['prototype']}
    centers=np.array([position(r) for r in bases.values()])
    near={u:r for u,r in records.items() if 'pos' in r['components'].get('Transform',{}) and
          np.any(np.max(abs(centers-position(r)),axis=1)<=2.01)}
    files=list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_deck.yml'))
    owners={r['prototype'] for r in near.values()}
    ids={m['id'] for _,group in files for m in group if owners.intersection(m.get('sourcePrototypes',[]))}
    models=bm.load_models(parsed_files=files,scene_model_ids=ids)
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    defs={k:inventory.component_map(resolver.resolve(k)) for k in owners if k}
    rec={u:r for u,r in records.items() if u in near or 'Map' in r['components'] or 'MapGrid' in r['components']}
    data=scene.build_scene(header,rec,catalog,models,defs);data['map']['path']=MAP;data['tiles']=[]
    data['instances']=[e for e in data['instances'] if e.get('modelId')]
    raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=False)
    dest=out/'deck.glb';dest.write_bytes(raw);roots,trace=placed_meshes(dest);art=Sources();reports=[]
    for u,r in bases.items():
        ref=r['prototype'];s=refs[ref]['sprite'];dx,dy=scene.finite_vector(s['offset'])
        src=np.asarray(art.frame(s['sprite'],s['layers'][0]['state'],DIRECTIONS[s['overrideDir']]))
        iy,ix=np.where(src[:,:,3]>0);x,y=position(r)
        points=np.c_[x+dx+(ix-31.5)/32,-y-dy+(iy-31.5)/32]
        z=np.zeros(len(points))
        for k,n in roots.items():
            px,_,py=n['translation']
            if max(abs(x-px),abs(-y-py))>2.5:continue
            heights,_=trace(n,points-[px,py],highest=True)
            z=np.maximum(z,heights)
        reports.append(dict(uid=u,prototype=ref,supportHeight=round(float(z.max()),6),
                            contactSamples=int(np.isclose(z,z.max(),atol=.000001).sum()),totalSamples=len(z), supportRuns=[[int(k),sum(1 for _ in v)] for k,v in groupby(np.rint(z*100000).astype(int))]))
    (out/'coffin-deck.json').write_text(json.dumps(reports,indent=2)+'\n')
    print([(r['uid'],r['supportHeight'],r['contactSamples']) for r in reports])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('out',type=Path);main(parser.parse_args().out)
