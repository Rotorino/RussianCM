"""Fit the existing Hunter table artwork and fixed cargo display to the shuttle desk."""
from copy import deepcopy
import json
import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from architecture_hunter_console_ensembles import SOURCE
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from map_fixture_batch import RSI_YAW_OFFSET
from measure_architecture_hunter_terminal_feet import common_rectangle


def surface_parts(frame,rect,base,top,label,batch):
    x,y,r,b=rect
    parts=[]
    for i,(l,t,r,b,paint) in enumerate(opaque_rects(frame.crop(rect))):
        parts.append(box(f'{label} {i}',((x+l-16)/32,(16-y-b)/32,base),((x+r-16)/32,(16-y-t)/32,top),
                         '#FFFFFF',surface=batch.surface(paint),surfaceAxis='XY'))
    return parts


def main():
    tables=json.loads((GENERATED/'architecture-hunter-shuttle-desk-support.json').read_bytes())['placements']
    deck,={r['deckTop'] for r in tables}
    pad,={tuple(c['padEdges']) for r in tables for c in r['controls'] if c['uid']==47}
    art=Sources()
    batch=SurfaceBatch('hunter_shuttle_desks','HunterShuttleDesks','CMU3DHunterShuttleDeskArt')
    table='CMUYautjaHunterShuttleConsoleBase'
    rsi='_RMC14/Structures/Furniture/Tables/hunter.rsi'
    frame=art.frame(rsi,'full')
    worktop=surface_parts(frame,(0,0,32,24),.77,.86,'worktop',batch)
    apron=surface_parts(frame,(0,24,32,28),.59,.83,'front apron',batch)
    models=[]
    for fitted in (False,True):
        floor=deck if fitted else 0
        feet=surface_parts(frame,(0,28,32,32),floor,.69,'front foot',batch)
        for x in (-.38,.34):
            feet.append(box('rear foot',(x,.25,floor),(x+.08,.33,.77),'#19191E'))
        parts=worktop+apron+feet
        models.append(dict(type='cmu3DModel',id='CMU3DHunterShuttleDesk'+('RaisedDeck' if fitted else ''),
                           label='Hunter shuttle console table',status='draft',sourcePrototypes=[] if fitted else [table],
                           referencePrototype=table,referenceRsi=rsi,referenceState='full',sourceDirections=1,
                           groundOffset='0,0',parts=parts,supportSurfaces=[p['label'] for p in worktop],
                           description='Fixed full-state alloy worktop and front apron. Worktop elevation follows the Hunter tables; concealed rear feet and apron depth are inferred.'))
    ref='CMUYautjaHunterShuttleSupplyTerminal'
    ids=['CMU3DHunterShuttleCargoDisplay'+s for s in ('South','North','East','West')]
    regions=[
        ((0,0,32,14),(0,14,32,32)),((0,0,32,32),None),
        ((14,0,32,32),(0,0,14,32)),((0,0,18,32),(18,0,32,32))]
    for i,model_id in enumerate(ids):
        frame=art.frame(SOURCE,'terminal',i)
        l,t,r,b=pad if i==0 else common_rectangle(np.asarray(frame)[:,:,3]>0)
        parts=[box('cargo console foot',((l-16)/32,(16-b)/32,0),((r-16)/32,(16-t)/32,2/32),'#27272A')]
        display,keys=regions[i]
        parts+=surface_parts(frame,display,2/32,.24,'display',batch)
        if keys:
            parts+=surface_parts(frame,keys,2/32,.11,'keys',batch)
        models.append(dict(type='cmu3DModel',id=model_id,label='Hunter cargo display',
                           status='draft',sourcePrototypes=[ref] if i==0 else [],referencePrototype=ref,referenceRsi=SOURCE,
                           referenceState='terminal',referenceDirection=i,sourceDirections=4,sourceSpriteOffset='0.25,0',
                           sourceSpriteRotates=True,directionalModels=ids,useEntityRotation=True,yawOffset=RSI_YAW_OFFSET[i],
                           groundOffset='0.25,0',placement='surface',parts=parts,
                           spriteStates={'terminal':dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                           description='Stock cargo display with a foot measured on the saved table. Display, keyboard and foot thickness are inferred.'))
    for source in (rsi,SOURCE):
        batch.credit(source,art.metadata[source])
    batch.write(models)


if __name__=='__main__':
    main()
