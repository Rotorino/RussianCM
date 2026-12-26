"""Build the saved globe pedestals, specimen cases and animated vats."""
from copy import deepcopy
import json

import numpy as np
from PIL import Image

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_beds import panels
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def vertical(image,state,batch):
    y,x = np.indices((32,32))
    if state=='globe':
        # The disc is transparent in the top half of the source. Keep its
        # original alpha once, with no second transmitting rear face.
        radius = (x-15.5)**2+(y-8)**2
        orb = radius<65
        shape = np.select([orb&(radius<16),orb&(radius<40),orb,
                           y>=27,(x<8)|(x>=24)], [.229,.185,.112,.154,.165],default=.262)
    else:
        shell = (y<=9)|(y>=24)
        shape = np.select([shell&(y>=29),shell,(x<11)|(x>=20)], [.143,.234,.148], default=.207)
    parts=[]
    for depth in np.unique(shape):
        for alpha in np.unique(image[:,:,3][shape==depth]):
            if not alpha:
                continue
            patch=image.copy()
            patch[:,:,3]=np.where((shape==depth)&(image[:,:,3]==alpha),255,0)
            for l,t,r,b,crop in opaque_rects(Image.fromarray(patch)):
                low = 0 if b==31 and state=='globe' else (32-b)/32
                color = '#FFFFFF' if alpha==255 else f'#FFFFFF{alpha:02X}'
                opt = {'singleSided':True} if alpha!=255 else {}
                parts.append(box('projection' if state=='globe' and t<16 else 'case',
                                 ((l-16)/32,-depth,low),((r-16)/32,depth,(32-t)/32),color,
                                 surface=batch.surface(crop),surfaceAxis='XZ',**opt))
    assert len(parts)<=128,len(parts)
    return parts


def vat(image,raised,batch):
    y,x=np.indices((32,32))
    basin=((x-18.5)/8.5)**2+((y-20)/6)**2 < 1
    control=(x>=2)&(x<=6)&(y>=13)&(y<=22)
    rim=((x-18.5)/10.5)**2+((y-20)/8)**2 < 1
    parts=[]
    for label,mask,top in [('well',basin,.695),('rim',rim&~basin,.787),
                           ('controls',control,.8),('cabinet',~(control|rim),.75)]:
        parts+=panels(image,mask,.054 if raised else 0,top,label,batch,'#FFFFFF',sides='#2C292A')
    assert len(parts)<=128,len(parts)
    return parts


def main():
    survey=json.loads((GENERATED/'architecture-hunter-exhibits.json').read_bytes())
    art=Sources()
    batch=SurfaceBatch('hunter_exhibits','HunterExhibits','CMU3DHunterExhibitArt')
    models=[]
    for ref,sprite in sorted(survey['sprites'].items()):
        state=sprite['layers'][0]['state']
        art.frame(SOURCE,state)
        spec, = [s for s in art.metadata[SOURCE]['states'] if s['name']==state]
        delays=spec.get('delays',[[1]])[0]
        offset=sprite.get('offset','0,0')
        dx,dy=(round(float(v)*32)/32 for v in offset.split(','))
        for raised in ([False,True] if state=='vat' else [False]):
            frames=[]
            for i in range(len(delays)):
                image=art.frame(SOURCE,state,0,i)
                parts=vat(image,raised,batch) if state=='vat' else vertical(np.array(image),state,batch)
                frames.append(dict(parts=parts))
            model=dict(type='cmu3DModel',id='CMU3DHunterExhibit'+ref.split('Machines')[1]+('RaisedDeck' if raised else ''),
                       label='Hunter '+state.replace('_',' '),status='draft',sourcePrototypes=[] if raised else [ref],
                       referencePrototype=ref,referenceRsi=SOURCE,referenceState=state,referenceDirection=0,
                       sourceDirections=1,sourcePinnedFacing=True,sourceSpriteOffset=offset,groundOffset=f'{dx},{dy}',
                       parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
                       description='Original fixed display with source frame timing. Globe curvature, case depth, foot extension and vat relief are inferred.')
            if state=='globe' and dy<0:
                model['placement']='surface'
            models.append(model)
    globe=next(m for m in models if m['id']=='CMU3DHunterExhibitGlobeSouth')
    for suffix,deck,base,foot in [('WestPlain',.003,.003,None),
                                   ('WestWhite',.055,0,(-3/32,3/32)),
                                   ('WestPair',.055,.003,(-3/32,3/32)),
                                   ('EastPlain',.057,0,(-6/32,-3/32))]:
        fitted=deepcopy(globe)
        fitted.update(id=globe['id']+suffix,sourcePrototypes=[],
                      description='Pedestal above the neighboring hide. The recessed bearing is inferred from the opaque support under the pedestal.')
        for frame in fitted['spriteStates']['globe']['frames']:
            for part in frame['parts']:
                for key in ('min','max'):
                    a,b,z=part[key].split(',')
                    part[key]=f'{a},{b}, {float(z)+deck:.6f}'
            if foot:
                frame['parts'].append(box('recessed bearing',(foot[0],-.025,base),(foot[1],.065,deck),'#362C29'))
        models.append(fitted)
    batch.credit(SOURCE,art.metadata[SOURCE])
    batch.write(models)


if __name__=='__main__':
    main()
