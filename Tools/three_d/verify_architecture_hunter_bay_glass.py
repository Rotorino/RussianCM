"""Check the fitted guard faces, floor bearings and complete furnished bay contacts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids


def main(directory):
    original = json.loads((GENERATED/'architecture-hunter-bay-glass.json').read_bytes())
    art = Sources()
    south = np.asarray(art.frame('CMU14/HunterShip/turf/walls/windows.rsi', 'rwindow', 0))
    battery = np.asarray(art.frame('CMU14/HunterShip/obj/structures/machinery/yautja_machines.rsi', 'smes'))
    yy, xx = np.where(south[:, :, 3] > 0)
    rows, hashes = [], {}
    for filename in original['exports']:
        path = directory/filename
        raw = path.read_bytes()
        hashes[filename] = sha256(raw).hexdigest()
        nodes, trace = placed_meshes(path)
        solids = {uid: exported_solids(raw, {uid: node})[uid] for uid, node in nodes.items()}
        for site in original['placements']:
            if filename != Path(site['path']).stem+'-'+site['mode']+'.glb':
                continue
            uid = site['pane']
            datum = site['cableAtSouthEdge']
            suffix = 'CableBay' if site['cables'] else 'OxygenBay'
            assert nodes[uid]['extras']['modelId'] == 'CMU3DHunterRedGlassSouth'+suffix
            rays = np.c_[(xx-15.5)/32, (31.5-yy)/32+datum]
            _, pixels = trace(nodes[uid], rays, front=True, highest=True)
            assert np.array_equal(pixels, south[yy,xx]), (uid, int(np.any(pixels != south[yy,xx], axis=1).sum()))
            if site['cables']:
                unit = site['uid']
                assert nodes[unit]['extras']['modelId'] == 'CMU3DHunterLowerPowerCabinet'
                assert np.allclose(nodes[unit]['translation'], nodes[uid]['translation'], atol=1e-6, rtol=0)
                by, bx = np.where(battery[:,:,3] > 0)
                sight = np.c_[(bx-15.5)/32, (31.5-by)/32+datum]
                front, color = trace(nodes[unit], sight, front=True, highest=True)
                guard, glass = trace(nodes[uid], sight, front=True, highest=True)
                assert np.array_equal(color, battery[by,bx])
                assert np.array_equal(glass[:,3], south[by,bx,3])
                assert np.all(guard[glass[:,3] > 0] > front[glass[:,3] > 0])
                case = solids[unit]
                assert abs(case[:,0,1].min()) < 1e-6 and abs(case[:,1,1].max() - .98675) < 1e-6
                for other, peer in solids.items():
                    if other == unit:
                        continue
                    spans = np.minimum(case[:,None,1], peer[None,:,1])-np.maximum(case[:,None,0], peer[None,:,0])
                    assert not (spans > 1e-6).all(axis=2).any(), (unit, other)
                assert abs(solids[site['router']][:,0,1].min()-case[:,1,1].max()-.03525) < 1e-6
            for pane in [uid, *site['sides']]:
                assert nodes[pane]['extras']['modelId'].endswith(suffix)
                side_samples = 0
                if pane != uid:
                    direction = 2 if 'East' in nodes[pane]['extras']['modelId'] else 3
                    side = np.asarray(art.frame('CMU14/HunterShip/turf/walls/windows.rsi', 'rwindow', direction))
                    sy, sx = np.where(side[:, :, 3] > 0)
                    side_rays = np.c_[(sx-15.5)/32, (sy+.5)/32*.96875-.5]
                    _, side_pixels = trace(nodes[pane], side_rays, highest=True)
                    assert np.array_equal(side_pixels, side[sy,sx]), pane
                    side_samples = len(sx)
                boxes = solids[pane]
                assert abs(boxes[:,0,1].min()) < 1e-6
                hits, contacts = {}, {}
                for other, peer in solids.items():
                    if other == pane:
                        continue
                    spans = np.minimum(boxes[:,None,1], peer[None,:,1])-np.maximum(boxes[:,None,0], peer[None,:,0])
                    overlap = (spans > 1e-6).all(axis=2)
                    touch = (spans >= -1e-6).all(axis=2) & ((spans > 1e-6).sum(axis=2) == 2)
                    if overlap.any():
                        hits[other] = int(overlap.sum())
                    if touch.any():
                        contacts[other] = int(touch.sum())
                assert not hits, (pane, hits)
                if pane == uid:
                    assert all(i in contacts for i in [*site['cables'], *site['sides']]), (uid, contacts)
                rows.append(dict(path=site['path'], mode=site['mode'], uid=pane,
                                 frontSamples=len(xx) if pane == uid else 0, sideSamples=side_samples, contacts=contacts,
                                 battery=site['uid'] if site['cables'] else None,
                                 batterySightlines=len(by) if site['cables'] else 0,
                                 bottom=float(boxes[:,0,1].min()), solidIntersections=hits))
    assert len(rows) == 24
    assert [r | {'mode':'whole'} for r in rows if r['mode']=='region'] == [r for r in rows if r['mode']=='whole']
    (GENERATED/'architecture-hunter-bay-glass-fit.json').write_text(
        json.dumps(dict(placements=rows, exports=hashes), indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    main(parser.parse_args().directory)
