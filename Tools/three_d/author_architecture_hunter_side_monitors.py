"""Reconstruct the side monitors from their two painted oblique views."""
import json
import numpy as np
from PIL import Image

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box

CENTER = 1.46


def targets():
    rows = json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    faces = json.loads((GENERATED/'architecture-hunter-side-screen-faces.json').read_bytes())['placements']
    by_key = {(f['path'],f['uid']):f for f in faces if f['mode']=='region'}
    monitors = [(r,by_key[r['path'],r['uid']]) for r in rows if r['visibleLayers']==[{'state':'smallmonitor'}]
                and r['spriteDirectionOverride'] in ('East','West')]
    assert len(monitors)==10
    assert all(f['backed']==f['sampled']==759 and len(f['hosts'])==1 for _,f in monitors)
    return monitors


def main():
    art = Sources()
    batch = SurfaceBatch('hunter_side_monitors','HunterSideMonitors','CMU3DHunterSideMonitorArt')
    models = []
    for side,sign,direction in [('East',1,2),('West',-1,3)]:
        sites = [r for r,f in targets() if r['spriteDirectionOverride']==side]
        ref, = {r['prototype'] for r in sites}
        assert all(r['spriteOffset']==[sign*.5,0] for r in sites)
        image = np.array(art.frame(SOURCE,'smallmonitor',direction))
        # Bezel slopes one row per column in each side projection. Remove this
        # shear without resampling. The south bezel gives the 20 pixel width.
        y,x = np.where(image[:,:,3]>0)
        u = (x if sign==1 else 31-x)-13
        v = y+u-10
        assert (u.min(),u.max(),v.min(),v.max()) == (0,10,0,16)
        face = np.zeros((17,11,4),dtype=np.uint8)
        face[v,10-u] = image[y,x]
        row,col = np.indices((17,11))
        glass = (col>=3)&(col<=8)&(row>=4)&(row<=12)
        parts = []
        for name,mask,depth in [('housing',~glass,3/32),('glass',glass,2.5/32)]:
            panel=face.copy()
            panel[~mask] = 0
            for l,t,r,b,crop in opaque_rects(Image.fromarray(panel)):
                left,right=sorted((sign*.522,sign*(.522-depth)))
                parts.append(box(name,(left,(12.5-20*r/11)/32,CENTER+(8.5-b)/32),
                                 (right,(12.5-20*l/11)/32,CENTER+(8.5-t)/32),
                                 '#FFFFFF',surface=batch.surface(crop),surfaceAxis='YZ'))
        models.append(dict(type='cmu3DModel',id='CMU3DHunterSideMonitor'+side,label='Hunter side monitor',
                           sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=SOURCE,status='draft',
                           sourcePinnedFacing=True,referenceDirection=direction,sourceDirections=4,referenceState='smallmonitor',
                           sourceSpriteOffset=f'{sign*.5},0',groundOffset='0,0',parts=parts,
                           spriteStates={'smallmonitor':dict(delays=[1],frames=[dict(parts=parts)])},
                           description='The saved oblique monitor is straightened along its diagonal bezel. The housing meets the measured hull at 0.522 tile. Height, depth and width from the south view are inferred.'))
    batch.credit(SOURCE,art.metadata[SOURCE])
    batch.write(models)


if __name__=='__main__':
    main()
