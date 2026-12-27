"""Measure side-wall contact over each display's painted length in its saved room."""
import argparse
import json
from pathlib import Path

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED, HULL
from architecture_hunter_console_ensembles import SOURCE
from author_redux_coverage import Sources
from measure_architecture_hunter_gallery import CENTER
from measure_architecture_hunter_terminal_feet import common_rectangle
from planet_placed_glb_check import placed_meshes


def main(meshes):
    inventory=json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())
    rows=[r for r in inventory['placements'] if r['context'].startswith('Hull') and
          r['spriteDirectionOverride'] in ('East','West')]
    art=Sources()
    results=[]
    for path in sorted({r['path'] for r in rows}):
        for mode in ('region','whole'):
            nodes,trace=placed_meshes(meshes/(Path(path).stem+'-'+mode+'.glb'))
            for row in (r for r in rows if r['path']==path):
                east=row['spriteDirectionOverride']=='East'
                state=row['visibleLayers'][0]['state']
                stock=np.asarray(art.frame(SOURCE,state,2 if east else 3))
                # Map Y is the negative glTF Z axis. The tracer's side projection
                # already reverses Z, so its horizontal coordinate increases north.
                painted_rows=np.where((stock[:,:,3]>0).any(axis=1))[0]
                x,y=row['position']
                dx,dy=row['spriteOffset']
                north=y+(round(dy*32)+15.5-painted_rows)/32
                z_steps=np.arange(-16,17)
                grid_y,grid_z=np.meshgrid(north,CENTER+z_steps/32)
                points=np.c_[grid_y.ravel(),grid_z.ravel()]
                expected=x+(.522 if east else -.522)
                hits=[]
                for uid,node in nodes.items():
                    wx,wz,wy=node['translation']
                    if not node['extras']['sourcePrototype'].startswith(HULL) or abs(abs(wx-x)-1)>1e-5 or (wx>x)!=east or abs(-wy-y)>1:
                        continue
                    surface,_=trace(node,points-[-wy,wz],side=True,lowest=east,highest=not east)
                    mask=np.isclose(surface+wx,expected,atol=1e-6,rtol=0).reshape(grid_y.shape)
                    if mask.any():
                        hits.append((uid,mask))
                supported=np.logical_or.reduce([mask for _,mask in hits]) if hits else np.zeros_like(grid_y,dtype=bool)
                results.append(dict(path=path,mode=mode,uid=row['uid'],prototype=row['prototype'],
                                    paintedRows=painted_rows.tolist(),zSteps=z_steps.tolist(),hullX=expected,
                                    backed=int(supported.sum()),sampled=supported.size,
                                    commonRectangle=common_rectangle(supported),hosts={u:int(m.sum()) for u,m in hits}))
    normalized=lambda mode:[r|{'mode':''} for r in results if r['mode']==mode]
    assert normalized('region')==normalized('whole') and len(results)==48
    target=GENERATED/'architecture-hunter-side-screen-faces.json'
    target.write_text(json.dumps(dict(placements=results,note='Each horizontal sample follows a painted stock row along map Y. Vertical samples span 1.46 +/- 0.5 tiles, a proposed range. A contact requires exported hull at the measured 0.522-tile face. Rectangle edges index the horizontal paintedRows and vertical zSteps arrays.'),indent=2)+'\n')
    print('Verified',len(results)//2,'side-display sections in both hull exports;',sum(bool(r['hosts']) for r in normalized('region')),'touch the expected face in the sampled band.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',type=Path)
    main(parser.parse_args().meshes)
