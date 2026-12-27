"""Measure the equipment beneath the twelve saved north-facing generator vents."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes


def main(meshes):
    ensemble=json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    rows=[r for r in ensemble['placements'] if 'ShowcaseTerminalNorth' in r['prototype']]
    art=Sources()
    checked=[]
    exports={}
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            f=meshes/f'{Path(path).stem}-{mode}.glb'
            exports[f.name]=sha256(f.read_bytes()).hexdigest()
            nodes,trace=placed_meshes(f)
            for r in (s for s in rows if s['path']==path):
                sprite=sprites[r['prototype']]
                assert sprite['overrideDir']=='North' and sprite['layers'][0]['state']=='terminal'
                image=np.asarray(art.frame(sprite['sprite'],'terminal',1))
                yy,xx=np.where(image[:,:,3]>0)
                x,y=np.add(r['position'],np.rint(np.array(r['spriteOffset'])*32)/32)
                points=np.c_[x+(xx-15.5)/32,-y+(yy-15.5)/32]
                neighbors={entry['uid']:entry['prototype'] for group in ('paintedCenter','pivot')
                           for entry in r['neighbors'][group] if entry['uid']!=r['uid']}
                surfaces={}
                for u,ref in neighbors.items():
                    if u not in nodes:
                        continue
                    px,h,pz=nodes[u]['translation']
                    high,_=trace(nodes[u],points-[px,pz],highest=True)
                    hit=np.isfinite(high)
                    if hit.any():
                        heights,counts=np.unique(np.round(high[hit]+h,6),return_counts=True)
                        surfaces[u]=dict(prototype=ref,topSamples={str(v):int(n) for v,n in zip(heights,counts)})
                checked.append(dict(path=path,uid=r['uid'],mode=mode,position=r['position'],
                                    paintedCenter=[x,y],sourcePixels=len(xx),sourceTint=sprite['layers'][0].get('color'),
                                    sampledSurfaces=surfaces,unexported={u:ref for u,ref in neighbors.items() if u not in nodes}))
    assert len(checked)==24
    assert [r|{'mode':'whole'} for r in checked if r['mode']=='region']==[r for r in checked if r['mode']=='whole']
    report=dict(placements=checked,exports=exports,scope='Top-surface coverage under each opaque original vent pixel. Heights measure the exported casings and glass at the saved pivots. A height sample by itself does not establish a mounting face.')
    (GENERATED/'architecture-hunter-generator-vents.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',type=Path)
    main(parser.parse_args().meshes)
