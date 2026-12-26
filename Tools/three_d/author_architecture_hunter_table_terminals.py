"""Fit the Hunter supply terminals to the two reinforced end tables."""
import json

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def bounds(label, edges, low, high, color, **material):
    l,t,r,b = edges
    return box(label, ((l-16)/32,(16-b)/32,low), ((r-16)/32,(16-t)/32,high),color,**material)


def main():
    rows = json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    feet = json.loads((GENERATED/'architecture-hunter-terminal-feet.json').read_bytes())['placements']
    edges = {f['uid']:f['pixelEdges'] for f in feet if f['mode']=='region'}
    batch = SurfaceBatch('hunter_table_terminals','HunterTableTerminals','CMU3DHunterTerminalArt')
    art = Sources()
    models = []
    for row in rows:
        if row['uid'] not in edges:
            continue
        east = row['spriteDirectionOverride']=='East'
        direction = 2 if east else 3
        frame = art.frame(SOURCE,'terminal',direction)
        parts = [bounds('terminal foot',edges[row['uid']],0,2/32,'#34323A')]
        # The side art shows a low key panel and a taller display folded up at the far end.
        for x0,x1,height in [(0,14,3),(14,16,5),(16,18,7),(18,20,9),(20,24,11)]:
            l,r = (x0,x1) if east else (32-x1,32-x0)
            strip = frame.crop((l,0,r,32))
            for left,top,right,bottom,crop in opaque_rects(strip):
                parts.append(bounds('key panel' if x0==0 else 'display housing',
                                    (l+left,top,l+right,bottom),2/32,height/32,'#FFFFFF',
                                    surface=batch.surface(crop),surfaceAxis='XY'))
        ref = row['prototype']
        offset = ','.join(str(v) for v in row['spriteOffset'])
        models.append(dict(type='cmu3DModel',id='CMU3DHunterTableTerminal'+row['spriteDirectionOverride'],
                           label='Hunter supply terminal',status='draft',sourcePrototypes=[ref],
                           referencePrototype=ref,referenceRsi=SOURCE,referenceState='terminal',
                           referenceDirection=direction,sourceDirections=4,sourcePinnedFacing=True,
                           sourceSpriteOffset=offset,groundOffset=offset,placement='surface',parts=parts,
                           spriteStates={'terminal':dict(frames=[dict(parts=parts)],delays=[1])},
                           description='Footprint measured on the saved reinforced table. Foot thickness, key panel height and display rise are inferred from the folded side profile.'))
    assert len(models)==2
    batch.credit(SOURCE,art.metadata[SOURCE])
    batch.write(models)


if __name__=='__main__':
    main()
