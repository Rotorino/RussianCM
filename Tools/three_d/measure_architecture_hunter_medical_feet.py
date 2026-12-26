"""Measure saved deck overlays beneath the colored X extent of each console and pod."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out, offset_beds=False):
    out.mkdir(exist_ok=True, parents=True)
    stock = json.loads((GENERATED/'architecture-hunter-medical-assemblies.json').read_bytes())
    owners = {uid for pair in stock['consoleNeighborhoods']
              for uid in [pair['console'], *(p['uid'] for p in pair['adjacentPods'])]}
    if offset_beds:
        owners = {r['uid'] for r in stock['placements'] if 'CMBedAbedSouthOffset' in r['prototype']}
    rows = [r for r in stock['placements'] if r['uid'] in owners]
    refs = {p['prototype'] for r in rows for p in r['neighbors']}
    files = list(bm.model_files(bm.WORLD_SOURCE/'colony_architecture_hunter_deck.yml'))
    models = bm.load_models(parsed_files=files, scene_model_ids={
        m['id'] for _, entries in files for m in entries if refs.intersection(m.get('sourcePrototypes', []))})
    bound = {ref for m in models for ref in m['sourcePrototypes']}
    inventory = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    defaults = furniture_defaults(bound & refs, inventory)
    checks, hashes, controls = [], {}, {}
    art = Sources()
    for path in sorted({r['path'] for r in rows}):
        group = [r for r in rows if r['path'] == path]
        ids = {p['uid'] for r in group for p in r['neighbors'] if p['prototype'] in bound}
        platforms = {p['uid']:r['position'] for r in group for p in r['neighbors'] if p['delta']==[0,0]
                     and p['prototype']=='CMUHunterShipObjStructurePropHunterFakePlatformHunterWestHunterPlatformWest'}
        if not ids:
            checks.extend(dict(uid=r['uid'], path=path, mode='saved map', deckOverlayHits={},
                               note='No modeled Hunter deck overlay in the one-tile neighborhood.') for r in group)
            continue
        header, records = scene.read_map(bm.ROOT/path)
        snapshot = {uid:r for uid,r in records.items()
                    if uid in ids or {'Map','MapGrid'}.intersection(r['components'])}
        data = scene.build_scene(header, snapshot, inventory, models, defaults)
        data['map']['path'] = path
        data['tiles'] = []
        for mode in ('region','whole'):
            raw,_ = export_region(data, models, [0,0,0], 10000, False, False, whole_scene=mode=='whole')
            file = out/f'{Path(path).stem}-{mode}.glb'
            file.write_bytes(raw)
            hashes[file.name] = sha256(raw).hexdigest()
            nodes,trace = placed_meshes(file)
            assert set(nodes) == ids
            # The saved lower control shares its tile with a narrow western platform.
            # Confirm the same trace sees that platform outside the painted columns.
            for uid, (x,y) in platforms.items():
                node = nodes[uid]
                gx, height, gy = node['translation']
                xx, yy = np.meshgrid(x+(np.arange(32)-15.5)/32, y+(np.arange(32)-15.5)/32)
                top,_ = trace(node, np.c_[xx.ravel()-gx,-yy.ravel()-gy], highest=True)
                hit = np.isfinite(top)
                assert hit.any()
                controls.setdefault(file.name, {})[uid] = dict(samples=int(hit.sum()),
                    gridX=[float(xx.ravel()[hit].min()),float(xx.ravel()[hit].max())],top=float(top[hit].max()+height))
            for row in group:
                appearance = stock['appearances'][row['prototype']]
                layer = appearance['layers'][0]
                left,top,right,bottom = layer['firstFrameBounds']
                width,height = layer['frameSize']
                ox,oy = scene.finite_vector(appearance['sprite'].get('offset','0,0'))
                x,y = row['position']
                cols = (np.arange(left,right)+.5-width/2)/32 + x + ox
                depths = (y+oy-(np.arange(top,bottom)+.5-height/2)/32) if offset_beds else y+(np.arange(32)-15.5)/32
                xx, yy = np.meshgrid(cols, depths)
                samples = np.c_[xx.ravel(), -yy.ravel()]
                if offset_beds:
                    image = art.frame(layer['rsi'],layer['layer']['state'],layer['direction'])
                    samples = samples[np.asarray(image)[top:bottom,left:right,3].ravel()>0]
                hits = {}
                for uid,node in nodes.items():
                    gx,gz,gy = node['translation']
                    top,_ = trace(node, samples-[gx,gy], highest=True)
                    z, count = np.unique(np.round(top[np.isfinite(top)]+gz, 6), return_counts=True)
                    if len(z):
                        hits[uid] = dict(zip(map(str,z),map(int,count)))
                check = dict(uid=row['uid'],path=path,mode=mode,samples=len(samples),
                             sourceFootprintX=[float(cols.min()),float(cols.max())], deckOverlayHits=hits)
                if offset_beds:
                    check['sourceFootprintY'] = [float(depths.min()),float(depths.max())]
                checks.append(check)
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    (out/'review.json').write_text(json.dumps(dict(placements=checks, exports=hashes, platformControl=controls,
        note=('Saved bed source bounds including both offsets.' if offset_beds else
              'Footprint survey samples each painted X column across the full pivot tile in depth. It records deck overlay geometry and does not set a final case depth.')),indent=2)+'\n')
    print(len(checks), 'placement footprint checks')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out', type=Path)
    parser.add_argument('--offset-beds', action='store_true')
    args = parser.parse_args()
    main(args.out,args.offset_beds)
