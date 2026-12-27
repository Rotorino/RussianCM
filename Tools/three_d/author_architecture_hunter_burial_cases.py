"""Seven ordinary Hunter burial cases with the stock single storage-door layer."""
from copy import deepcopy
import json

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    rows=json.loads((GENERATED/'architecture-hunter-coffins.json').read_bytes())['placements']
    ref,={r['prototype'] for r in rows}
    source,={r['sprite'] for r in rows}
    art=Sources()
    batch=SurfaceBatch('hunter_burial_cases','HunterBurialCases','CMU3DHunterBurialArt')
    poses={}
    for state in ('pred_coffin','pred_coffin_open'):
        im=art.frame(source,state)
        assert im.getbbox()==(1,12,31,32)
        assert im.getchannel('A').crop((1,12,31,32)).getextrema()==(255,255)
        parts=[]
        def panel(label,rect,lo,hi,axis):
            crop=im.crop(rect)
            parts.append(box(label,lo,hi,'#FFFFFF',surface=batch.surface(crop),surfaceAxis=axis))
        # The nine rows below the front rim depict a separate, inscribed vertical face.
        # Eleven rows above it describe the horizontal lid or the exposed lining.
        panel('front inscription',(1,23,31,32),(-15/32,-.275,0),(15/32,-.225,.36),'XZ')
        def top(label,l,t,r,b,low,high):
            panel(label,(l,t,r,b),((l-16)/32,(17.5-b)*.05,low),((r-16)/32,(17.5-t)*.05,high),'XY')
        top('front rim',1,22,31,23,.36,.38)
        top('rear rim',1,12,31,13,0,.38)
        top('left return',1,13,2,22,0,.38)
        top('right return',30,13,31,22,0,.38)
        if state=='pred_coffin':
            top('recessed lid',2,13,30,22,.33,.37)
            parts.append(box('case bottom',(-14/32,-.225,0),(14/32,.225,.05),'#635447'))
        else:
            top('lining',2,13,30,22,0,.05)
        poses[state]=dict(frames=[dict(parts=parts)],delays=[1])
    model=dict(type='cmu3DModel',id='CMU3DHunterBurialCase',status='draft',label='Hunter burial case',
               sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=source,referenceState='pred_coffin',
               referenceDirection=0,sourceDirections=1,sourcePinnedFacing=True,groundOffset='0,0.15625',
               sourceSpriteOffset='0,0.1563',spriteStates=poses,parts=poses['pred_coffin']['frames'][0]['parts'],
               description='Single storage door. Stock rim and inscription with inferred .55 depth, .38 height and .05 lining.')
    raised=deepcopy(model)
    raised.update(id=model['id']+'RaisedDeck',sourcePrototypes=[])
    for pose in raised['spriteStates'].values():
        for part in pose['frames'][0]['parts']:
            for key in ('min','max'):
                x,y,z=map(float,part[key].split(','))
                part[key]=f'{x}, {y}, {z+.054:.6f}'
    batch.credit(source,art.metadata[source])
    batch.write([model,raised])


if __name__=='__main__':
    main()
