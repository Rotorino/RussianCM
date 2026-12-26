"""Build Hunter single- and double-door storage closets from their saved source layers."""
from collections import defaultdict
from copy import deepcopy
import json
from math import acos,degrees,sqrt

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_refrigerators import painted_panel
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def closet(batch,art,src,double):
    opened,closed = art.frame(src,'open'),art.frame(src,'closed')
    l,_,r,base = closed.getbbox()
    y,x = np.indices((32,32))
    header = 8 if double else 10
    hinges = [(1,6,6),(25,30,25)] if double else [(3,8,8)]
    core = (x>=6)&(x<25) if double else (x>=8)&(x<23)
    interior = core&(y>=header)
    frame = (x<l+2)|(x>=r-2)|(y<header)|(y>=base-2)
    back = []
    shoulder = frame&((x==l)|(x==r-1))&(y>=header)&(y<base-2) if double else np.zeros_like(frame)
    painted_panel(batch,back,closed,frame&~shoulder,'case edges',-.17,.23,origin=base)
    if double:
        painted_panel(batch,back,closed,shoulder,'recessed outer return',-.17,.18,origin=base)
    painted_panel(batch,back,closed,~frame,'closed door face',-.20,-.17,origin=base)
    back.append(box('rear case',((l+2-16)/32,.20,2/18),((r-2-16)/32,.23,(base-header)/18),'#272727'))
    exposed = []
    leading = (x==6)|(x==24) if double else (x==8)|(x==22)
    shelves = np.isin(y,[15,24]) if double else np.zeros_like(interior)
    case = (y<header)|(interior&(leading|(y>=base-2)))
    painted_panel(batch,exposed,opened,case,'exposed case',-.17,.23,origin=base)
    painted_panel(batch,exposed,opened,interior&shelves&~case,'shelf edge',-.165,.23,origin=base)
    painted_panel(batch,exposed,opened,interior&~(case|shelves),'interior lining',.20,.23,origin=base)
    for start,end,hinge in hinges:
        cosine = (end-start)/((r-l)/len(hinges))
        sine = sqrt(1-cosine*cosine)
        strip = 1/(32*cosine)
        for col in range(start,end):
            pixels = np.array(opened)
            pixels[(x!=col)|(y<header)] = 0
            ys = np.nonzero(pixels[:,:,3])[0]
            if not len(ys):
                continue
            top,bottom = int(ys.min()),int(ys.max())+1
            cx = (col+.5-16)/32
            cy = -.17-abs(col+.5-hinge)*strip*sine
            # Descending source columns encode the open leaf's approach to the observer.
            # Keep the leaf upright and preserve each column's painted cutouts.
            for _,t,_,b,crop in opaque_rects(Image.fromarray(pixels)):
                height = (base-header)/18
                lo = .006+height*(bottom-b)/(bottom-top)
                hi = .006+height*(bottom-t)/(bottom-top)
                exposed.append(box('open door leaf',(cx-strip/2,cy-.009,lo),(cx+strip/2,cy+.009,hi),
                                   '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ',
                                   yaw=degrees(acos(cosine))*(1 if hinge==end else -1)))
    return {k:dict(frames=[dict(parts=v)],delays=[1]) for k,v in [('closed',back),('open',exposed)]}


def main():
    survey = json.loads((GENERATED/'architecture-hunter-storage-cabinets.json').read_bytes())
    groups = defaultdict(list)
    for ref,fam in survey['families'].items():
        if fam['visuals']['stateDoorOpen']=='open':
            s = fam['sprite']
            groups[s['sprite'],s.get('offset','0,0')].append(ref)
    groups['CMU14/HunterShip/obj/structures/machinery/yautja_machines.rsi','0,0'].append('CMUHunterShipPlacedCMLockerFridgeClosedSouthVariant02')
    groups['CMU14/Yautja/Structures/32x32_hunter_props.rsi','0,0'].append('CMUHunterShipPlacedCMLockerFridgeClosedSouth')
    art = Sources()
    batch = SurfaceBatch('hunter_storage_closets','HunterStorageClosets','CMU3DHunterClosetArt')
    models = []
    for (src,offset),refs in sorted(groups.items()):
        double = src.endswith('32x32_hunter_props.rsi')
        poses = closet(batch,art,src,double)
        dx,dy = [round(float(v)*32) for v in offset.split(',')]
        suffix = f'{dx}x{dy}'.replace('-','Neg')
        models.append(dict(type='cmu3DModel',id='CMU3DHunterStorageCloset'+('Double' if double else 'Single')+suffix,
            label='Hunter storage closet',status='draft',sourcePrototypes=sorted(refs),referencePrototype=sorted(refs)[0],
            referenceRsi=src,referenceState='closed',sourceDirections=1,sourceSpriteOffset=offset,
            groundOffset=f'{dx/32},{dy/32}',parts=poses['closed']['frames'][0]['parts'],spriteStates=poses,
            description='Saved hinged storage closet. Source pivot and door paint are retained. Upright height, cabinet depth, rear corner returns and leaf swing are inferred.'))
        batch.credit(src,art.metadata[src])
    assert sum(len(m['sourcePrototypes']) for m in models)==23
    base=next(m for m in models if m['id']=='CMU3DHunterStorageClosetDouble0x0')
    raised=deepcopy(base)
    raised.update(id=base['id']+'RaisedDeck',sourcePrototypes=[])
    for pose in raised['spriteStates'].values():
        for part in pose['frames'][0]['parts']:
            for key in ('min','max'):
                x,y,z=map(float,part[key].split(','))
                part[key]=f'{x}, {y}, {z+.054:.6f}'
    batch.write([*models,raised])


if __name__=='__main__':
    main()
