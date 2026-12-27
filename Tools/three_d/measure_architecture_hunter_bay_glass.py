"""Measure the saved glass, router and terminal contacts in both Hunter engine bays."""
import argparse
import json
from hashlib import sha256
from pathlib import Path

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids


def main(directory):
    art = Sources()
    windows = 'CMU14/HunterShip/turf/walls/windows.rsi'
    machines = 'CMU14/HunterShip/obj/structures/machinery/yautja_machines.rsi'
    south = np.asarray(art.frame(windows, 'rwindow', 0))
    assert np.all(south[:14, :, 3] == 0) and np.all(south[14:, :, 3] > 0)
    rows, hashes = [], {}
    for family, ids, state in [('oxygen', (204382, 204383), 'blue'), ('power', range(101931, 101939), 'smes')]:
        survey = json.loads((GENERATED/f'architecture-hunter-{family}-{"bays" if family == "oxygen" else "cabinets"}.json').read_bytes())
        sites = [r for r in survey['placements'] if r['uid'] in ids]
        assert len(sites) == len(ids)
        frame = np.asarray(art.frame(machines, state))
        yy, xx = np.where(frame[:, :, 3] != 0)
        alpha = south[yy, xx, 3]
        for mode in ('region', 'whole'):
            path = directory/f'{Path(sites[0]["path"]).stem}-{mode}.glb'
            raw = path.read_bytes()
            hashes[path.name] = sha256(raw).hexdigest()
            nodes, _ = placed_meshes(path)
            solids = {u: exported_solids(raw, {u: n})[u] for u, n in nodes.items()}
            for site in sites:
                x, y = site['position']
                def in_cell(uid):
                    px, _, pz = nodes[uid]['translation']
                    return abs(px-x) < .5 and abs(pz+y) < .5
                local = {u: n['extras']['modelId'] for u,n in nodes.items() if in_cell(u)}
                pane, = [u for u,m in local.items() if m == 'CMU3DHunterRedGlassSouth']
                router, = [u for u,m in local.items() if m.endswith('RouterRouterSouth')]
                sides = [u for u,m in local.items() if m in ('CMU3DHunterRedGlassWest', 'CMU3DHunterRedGlassEast')]
                cables = [u for u,m in local.items() if m.startswith('CMU3DHunterCable')]
                assert len(sides) == int(state == 'blue') and len(cables) == int(state == 'smes')
                glass = [pane, *sides]
                hits = []
                for i,u in enumerate(glass):
                    for v in [*glass[i+1:], router, *cables]:
                        a,b = solids[u], solids[v]
                        spans = np.minimum(a[:,None,1], b[None,:,1])-np.maximum(a[:,None,0], b[None,:,0])
                        hits.append(dict(window=u, neighbor=v, solidPairs=int((spans > 1e-6).all(axis=2).sum())))
                wire = 0.
                if cables:
                    cable = solids[cables[0]]
                    wire = float(cable[cable[:,1,2] > -y+.46,1,1].max())
                rows.append(dict(path=site['path'], uid=site['uid'], mode=mode, pane=pane, sides=sides,
                                 router=router, cables=cables, intersections=hits,
                                 routerUnderside=round(float(solids[router][:,0,1].min()),6),
                                 cableAtSouthEdge=round(wire,6), stockUncovered=int((alpha==0).sum()),
                                 stockTranslucent=int(((alpha>0)&(alpha<255)).sum()), stockOpaque=int((alpha==255).sum())))
    assert [r | {'mode':'whole'} for r in rows if r['mode']=='region'] == [r for r in rows if r['mode']=='whole']
    (GENERATED/'architecture-hunter-bay-glass.json').write_text(
        json.dumps(dict(placements=rows, exports=hashes),indent=2)+'\n',encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    main(parser.parse_args().directory)
