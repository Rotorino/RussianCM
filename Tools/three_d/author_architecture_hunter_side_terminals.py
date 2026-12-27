"""Form the fourteen side supply stations from the pinned key trays and oblique bezels."""
import json

import numpy as np
from PIL import Image

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_side_monitors import CENTER
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def targets():
    rows = json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    faces = json.loads((GENERATED/'architecture-hunter-side-screen-faces.json').read_bytes())['placements']
    by_key = {(f['path'],f['uid']):f for f in faces if f['mode']=='region'}
    selected = [(r,by_key[r['path'],r['uid']]) for r in rows if (r['path'],r['uid']) in by_key
                and r['visibleLayers']==[{'state':'terminal'}]]
    assert len(selected)==14
    return selected


def main():
    art = Sources()
    batch = SurfaceBatch('hunter_side_terminals','HunterSideTerminals','CMU3DHunterSideTerminalArt')
    models = []
    sites = targets()
    for ref in sorted({r['prototype'] for r,f in sites}):
        rows = [(r,f) for r,f in sites if r['prototype']==ref]
        r = rows[0][0]
        east = r['spriteDirectionOverride']=='East'
        sign, direction = (1,2) if east else (-1,3)
        source = np.array(art.frame(SOURCE,'terminal',direction))
        dy = round(r['spriteOffset'][1]*32)
        # The closest two units are thirteen source pixels apart. Center the
        # reduced tray span on the stock row midpoint and keep their common seam.
        assert all(a['spriteOffset']==r['spriteOffset'] and f['commonRectangle'][0]<=12 and
                   f['commonRectangle'][2]>=19 for a,f in rows)
        row,col = np.indices((32,32))
        normalized = col if east else 31-col
        key = (normalized<=14)&(row>=11)
        y,x = np.where((source[:,:,3]>0)&~key)
        u = normalized[y,x]-14
        v = y+u-9
        assert u.min()>=0 and u.max()<=9 and v.min()>=0 and v.max()<=16
        panel = np.zeros((17,10,4),dtype=np.uint8)
        panel[v,9-u] = source[y,x]
        a,b = np.indices((17,10))
        glass = (b>=3)&(b<=8)&(a>=4)&(a<=12)
        parts = []
        def extent(near,far):
            return sorted((sign*near,sign*far))
        for label,mask,depth in [('bezel',~glass,3/32),('display',glass,2.5/32)]:
            rect = panel.copy()
            rect[~mask]=0
            left,right=extent(.5-depth,.5)
            for l,t,rr,bottom,crop in opaque_rects(Image.fromarray(rect)):
                parts.append(box(label,(left,(4.5-13*rr/10)/32,CENTER+(8.5-bottom)/32),
                                 (right,(4.5-13*l/10)/32,CENTER+(8.5-t)/32),
                                 '#FFFFFF',surface=batch.surface(crop),surfaceAxis='YZ'))
        tray = source.copy()
        tray[~key]=0
        def tray_y(row):
            return (-2+(18-row)*13/14)/32
        for l,t,rr,bottom,crop in opaque_rects(Image.fromarray(tray)):
            left,right = (l/32,rr/32) if east else ((l-32)/32,(rr-32)/32)
            parts.append(box('key tray',(left,tray_y(bottom),CENTER-10.5/32),
                             (right,tray_y(t),CENTER-8.5/32),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
        left,right = extent(.5,.522)
        parts.append(box('hull pad',(left,-5/32,CENTER-4/32),(right,1/32,CENTER+4/32),'#3D3836'))
        models.append(dict(type='cmu3DModel',id='CMU3DHunterSideTerminal'+ref.split('SupplyTerminal')[1],
                           label='Hunter side supply terminal',status='draft',sourcePrototypes=[ref],referencePrototype=ref,
                           referenceRsi=SOURCE,referenceDirection=direction,referenceState='terminal',sourceDirections=4,
                           sourcePinnedFacing=True,sourceSpriteOffset=','.join(map(str,r['spriteOffset'])),groundOffset=f'0,{dy/32}',
                           parts=parts,spriteStates={'terminal':dict(delays=[1],frames=[dict(parts=parts)])},
                           description='The stock key tray and straightened display meet at the lower bezel. Projection depth, pad, elevation and thirteen-pixel width between adjacent stations are inferred.'))
    batch.credit(SOURCE,art.metadata[SOURCE])
    batch.write(models)


if __name__=='__main__':
    main()
