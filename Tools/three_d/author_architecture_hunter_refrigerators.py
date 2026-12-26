"""Author the free-standing Hunter refrigerators and their two outward folding doors."""
import json
from copy import deepcopy
from math import acos, degrees, sqrt

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def painted_panel(batch,parts,image,mask,label,near,far,raised=0,origin=31):
    pixels = np.array(image)
    pixels[~mask] = 0
    for l,t,r,b,crop in opaque_rects(Image.fromarray(pixels)):
        # The source projects the recessed sill two pixels above the front doors.
        # Correct this vertical displacement only below its last shelf.
        def height(y):
            return (origin-y-raised*max(0,min(1,(y-20)/9)))/18
        lo,hi = height(b),height(t)
        parts.append(box(label,((l-16)/32,near,lo),((r-16)/32,far,hi),'#272727'))
        parts.append(box(label+' paint',((l-16)/32,near-.001,lo),((r-16)/32,near,hi),
                         '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))


def main():
    survey = json.loads((GENERATED/'architecture-hunter-storage-cabinets.json').read_bytes())
    refs = sorted(ref for ref,v in survey['families'].items() if v['visuals']['stateDoorOpen']=='fridgeopen')
    source, = {survey['families'][r]['sprite']['sprite'] for r in refs}
    assert len(refs)==5
    refs.append('CMUHunterShipPlacedCMLockerFridgeFridge1South')
    art = Sources()
    opened = art.frame(source,'fridgeopen')
    closed = art.frame(source,'fridge1')
    batch = SurfaceBatch('hunter_refrigerators','HunterRefrigerators','CMU3DHunterFridgeArt')
    y,x = np.indices((32,32))
    body = []
    wide = (x>=9)&(x<22)
    header = y<5
    shelves = wide&np.isin(y,[9,14,19])
    sill = wide&(y>=27)
    jamb = ((x==9)|(x==21))&~(header|shelves|sill)
    painted_panel(batch,body,opened,header,'upper case',-.18,.24)
    painted_panel(batch,body,opened,shelves,'shelf edge',-.177,.24)
    painted_panel(batch,body,opened,sill,'recessed sill',-.17,.24,2)
    painted_panel(batch,body,opened,jamb,'door jamb',-.18,.24,2)
    painted_panel(batch,body,opened,wide&~(header|shelves|sill|jamb),'rear compartment',.20,.24,2)
    poses = {}
    shut = []
    frame = (x<=8)|(x>=22)|(y<5)|(y>=28)
    painted_panel(batch,shut,closed,frame,'case perimeter',-.18,.24)
    painted_panel(batch,shut,closed,~frame,'closed doors',-.20,-.18)
    # Close the case behind the door faces to retain a physical rear and side walls.
    shut.append(box('back of cabinet',(-7/32,.20,2/18),(6/32,.24,26/18),'#292929'))
    poses['fridge1']=dict(frames=[dict(parts=shut)],delays=[1])
    for left in [True,False]:
        columns = range(3,9) if left else range(22,28)
        hinge = 9 if left else 22
        cosine = 6/8
        sine = sqrt(1-cosine*cosine)
        strip = 1/(32*cosine)
        for col in columns:
            layer = np.array(opened)
            layer[(x!=col)|(y<5)]=0
            top = int(np.nonzero(layer[:,:,3])[0].min())
            for l,t,r,b,crop in opaque_rects(Image.fromarray(layer)):
                cx = (col+.5-16)/32
                distance = abs(col+.5-hinge)*strip
                cy = -.18-distance*sine
                # The painted door tops descend toward the viewer. The physical
                # door has a level hinge axis and both outer ends clear the floor.
                ztop = (31-5-(t-top))/18
                zbottom = ztop-(b-t)/18
                body.append(box('open left leaf' if left else 'open right leaf',
                                (cx-strip/2,cy-.01,zbottom),(cx+strip/2,cy+.01,ztop),'#FFFFFF',
                                surface=batch.surface(crop),surfaceAxis='XZ',
                                yaw=degrees(acos(cosine))*(1 if left else -1)))
    poses['fridgeopen']=dict(frames=[dict(parts=body)],delays=[1])
    assert all(len(v['frames'][0]['parts'])<=128 for v in poses.values())
    model=dict(type='cmu3DModel',id='CMU3DHunterRefrigerator',label='Hunter refrigerator',status='draft',
               sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=source,referenceState='fridge1',
               sourceDirections=1,sourceSpriteOffset='0,0',parts=shut,spriteStates=poses,
               description='Double-door refrigerator. Case depth, shelf projection, upright height and door swing are inferred from the two storage states.')
    raised = deepcopy(model)
    raised.update(id=model['id']+'RaisedDeck',sourcePrototypes=[])
    for pose in raised['spriteStates'].values():
        for part in pose['frames'][0]['parts']:
            for key in ('min','max'):
                x,y,z = map(float,part[key].split(','))
                part[key] = f'{x}, {y}, {z+.05:.6f}'
    batch.credit(source,art.metadata[source])
    batch.write([model,raised])


if __name__=='__main__':
    main()
