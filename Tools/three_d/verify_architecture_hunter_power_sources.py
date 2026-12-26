"""Compare saved Hunter cable visibility and the battery's stock window layer with both exports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from subfloor_visibility import SubfloorVisibility
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(meshes,out):
    survey=json.loads((GENERATED/'architecture-hunter-power-cabinets.json').read_bytes())
    inventory=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    queue=json.loads((GENERATED/'architecture-ship-assembly-queue.json').read_bytes())
    cables=[(p,u,r) for group in queue['placements'].values() for p,u,r in group if r.startswith('CMUHunterShipPlacedCableTerminalTerm')]
    defaults=furniture_defaults({r for _,_,r in cables},inventory)
    tiles={e['id']:e for e in inventory['tiles']}
    cable_sites=[]
    for path in sorted({p for p,_,_ in cables}):
        header,records=scene.read_map(bm.ROOT/path)
        owner=SubfloorVisibility(header,records,defaults,tiles,scene.WorldTransforms(records,defaults),scene.decode_chunk,inventory.get('mapTileMigrations',{}))
        for p,u,r in cables:
            if p!=path:
                continue
            assert records[u]['prototype']==r
            visible,reason,tile=owner.check(u)
            cable_sites.append(dict(path=path,uid=u,prototype=r,visible=visible,reason=reason,tile=tile))
    art=Sources()
    cabinet=art.frame('CMU14/HunterShip/obj/structures/machinery/yautja_machines.rsi','smes')
    window=art.frame('CMU14/HunterShip/turf/walls/windows.rsi','rwindow',0)
    mask=np.asarray(cabinet)[:,:,3]>0
    alpha=np.asarray(window)[:,:,3]
    stock=dict(painted=int(mask.sum()),uncovered=int((mask&(alpha==0)).sum()),translucentLayer=int((mask&(alpha>0)&(alpha<255)).sum()),opaqueLayer=int((mask&(alpha==255)).sum()))
    probes=[]
    bands=json.loads((meshes/'review.json').read_bytes())
    for mode in ('region','whole'):
        file=meshes/f'huntership_lower-{mode}.glb'
        nodes,trace=placed_meshes(file)
        for row in survey['placements']:
            if not row['path'].endswith('/huntership_lower.yml'):
                continue
            same=[p for p in row['neighbors'] if p['delta']==[0,0]]
            wid,= [p['uid'] for p in same if 'ToughenedRwindowSouth' in p['prototype']]
            rid,= [p['uid'] for p in same if 'EngineRouter' in p['prototype']]
            x,y=row['position']
            xx,zz=np.meshgrid(np.arange(3,29),np.arange(1,32))
            points=np.c_[x+(xx.ravel()-15.5)/32,(32-zz.ravel()+.5)/32]
            w=nodes[wid]
            near,color=trace(w,points-np.array(w['translation'])[:2],front=True,highest=True)
            assert np.isfinite(near).all()
            probes.append(dict(path=row['path'],mode=mode,uid=row['uid'],router=rid,window=wid,
                               cabinSamples=len(color),opaqueCabinSamples=int((color[:,3]==255).sum()),
                               paneOffsetFromPivot=sorted(set(np.round(near+w['translation'][2]+y,6))),
                               sourcePane=stock))
    assert len(cable_sites)==12 and len(probes)==16
    assert [r|{'mode':'whole'} for r in probes if r['mode']=='region']==[r for r in probes if r['mode']=='whole']
    out.write_text(json.dumps(dict(cables=cable_sites,lowerCabinSightlines=probes,supportExports=bands['exports'],
        supportSurveySha256=sha256((meshes/'review.json').read_bytes()).hexdigest(),
        scope='Saved source visibility uses the normal anchored SubFloorHide owner and tile. Cabin rays look north at the one-tile-high equipment zone behind the current red window. The configured stock layer covers only part of the battery and transmits color over most of that area.'),indent=2)+'\n')
    print(len(cable_sites),'terminals;',sum(r['visible'] is False for r in cable_sites),'covered')
    print(probes[0])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    main(args.meshes,args.out)
