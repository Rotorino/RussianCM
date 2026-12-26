"""Replay every saved orbital-console seat facing against the original RSI."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

import build_models as bm
import inventory
import scene
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_mohawk_seats import check_face
from verify_architecture_printed_mounts import read_mount_cells


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    out=parser.parse_args().out
    out.mkdir(exist_ok=True,parents=True)
    owner='RMCOrbitalCannonChair'
    models=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_orbital_seat.yml')
    catalog=json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    defaults=inventory.component_map(inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity']).resolve(owner))
    art=Sources()
    placements=[]
    for path in sorted({m['path'] for m in catalog['maps'] if owner in m['prototypeCounts']}):
        file=bm.ROOT/path
        group,=re.findall(rb'(?ms)^- proto: RMCOrbitalCannonChair\s*\n(.*?)(?=^- proto:|\Z)',file.read_bytes())
        ids={int(uid) for uid in re.findall(rb'(?m)^  - uid: (\d+)',group)}
        header,records=read_mount_cells(file,[dict(uid=uid,neighbors=[]) for uid in ids],catalog)
        data=scene.build_scene(header,records,catalog,models,{owner:defaults})
        data['map']['path']=path
        data['tiles']=[]
        data['instances']=[e for e in data['instances'] if e['id'] in ids]
        for whole in (False,True):
            raw,_=export_region(data,models,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            match=out/(file.stem+('-whole' if whole else '-region')+'.glb')
            match.write_bytes(raw)
            roots,trace=placed_meshes(match)
            assert roots.keys()==ids,(path,data['instances'])
            for uid,node in roots.items():
                xf=records[uid]['components']['Transform']
                direction=(0,2,1,3)[round(scene.radians(xf['rot'])/1.5707963267948966)%4]
                model=next(m for m in models if m['id']==node['extras']['modelId'])
                assert model['referenceDirection']==direction and node['extras']['matchKind']=='exact'
                x,y=scene.finite_vector(xf['pos'])
                assert node['translation']==[x,0,-y]
                check_face(node,trace,art.frame(model['referenceRsi'],'ob_chair',direction))
                if not whole:
                    placements.append(dict(path=path,uid=uid,direction=direction,position=[x,y]))
    assert len(placements)==6
    assets={m['id']+'.glb':bm.glb_bytes(m) for m in models}
    manifest=json.dumps({k:sha256(v).hexdigest() for k,v in assets.items()},indent=2,sort_keys=True).encode()
    folder=out.parent/('orbital-seat-'+sha256(manifest).hexdigest()[:12])
    folder.mkdir(exist_ok=True)
    for name,raw in {**assets,'snapshot.json':manifest,'placements.json':json.dumps(placements,indent=2).encode()}.items():
        dest=folder/name
        if dest.exists():
            assert dest.read_bytes()==raw
        else:
            dest.write_bytes(raw)
    print(folder,len(placements),'saved seats')


if __name__=='__main__':
    main()
