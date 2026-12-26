"""Model the arcade shell from all four RSI elevations around one rotating physical cabinet."""
from copy import deepcopy
from itertools import groupby
import numpy as np
from PIL import Image
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_ship_hulls import box

RSI = 'Structures/Machines/arcade.rsi'


def cabinet(batch,art,overlay=None,frame=0):
    sides = [art.frame(RSI,'arcade',d) for d in range(4)]
    layers = [art.frame(RSI,overlay,d,frame if d==0 else 0) for d in range(4)] if overlay else None
    east = np.array(sides[2])[:,:,3]
    parts = []
    def runs(row):
        changes = np.diff(np.r_[False,row!=0,False].astype(int))
        return tuple(zip(np.flatnonzero(changes==1),np.flatnonzero(changes==-1)))
    for profile,rows in groupby(range(1,32),key=lambda y:runs(east[y])):
        ys = list(rows)
        t,b = ys[0],ys[-1]+1
        for l,r in profile:
            near,far = (16-r)/32,(16-l)/32
            # Keep the rear paint within the source side silhouette at the wall-facing edge.
            if l == profile[0][0]:
                far -= .007 if t == 1 else .001
            low,high = (32-b)/24,(32-t)/24
            parts.append(box('cabinet body',(-.3125,near,low),(.3125,far,high),'#54515C'))
            faces = [(2,(l,t,r,b),(-.3135,near,low),(-.3125,far,high),'YZ'),
                     (3,(31-r,t,31-l,b),(.3125,near,low),(.3135,far,high),'YZ')]
            if r==profile[-1][1]:
                faces.append((0,(6,t,26,b),(-.3125,near-.001,low),(.3125,near,high),'XZ'))
            if l==profile[0][0]:
                faces.append((1,(6,t,26,b),(-.3125,far,low),(.3125,far+.001,high),'XZ'))
            for d,rect,lo,hi,axis in faces:
                image = sides[d].crop(rect)
                if d in (1,3):
                    image=image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                parts.append(box('painted cabinet',lo,hi,'#FFFFFF',surface=batch.surface(image),surfaceAxis=axis))
                if not layers:
                    continue
                patch=layers[d].crop(rect)
                if patch.getbbox() is None:
                    continue
                if d in (1,3):
                    patch=patch.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                lower,upper=list(lo),list(hi)
                k=1 if d<2 else 0
                if d in (0,2):
                    upper[k]=lo[k]
                    lower[k]=lo[k]-.0005
                else:
                    lower[k]=hi[k]
                    upper[k]=hi[k]+.0005
                label='service panel' if overlay=='panel' else 'game screen'
                parts.append(box(label,lower,upper,'#FFFFFF',surface=batch.surface(patch),surfaceAxis=axis,
                                 **({'unshaded':True} if label=='game screen' else {})))
    return parts


def main():
    batch=SurfaceBatch('arcades','ArcadeCabinets','CMU3DArcadePaint')
    art, models=Sources(),[]
    for ref,screen,refs in [('SpaceVillainArcade','screen_spacevillain',['SpaceVillainArcade','SpaceVillainArcadeFilled']),
                            ('BlockGameArcade','screen_blockgame',['BlockGameArcade'])]:
        body=cabinet(batch,art)
        states={'arcade':dict(frames=[dict(parts=body)],delays=[1]),
                'panel':dict(frames=[dict(parts=cabinet(batch,art,'panel'))],delays=[1])}
        source=next(s for s in art.metadata[RSI]['states'] if s['name']==screen)
        delays=list(source['delays'][0])
        longest=max(map(sum,source['delays']))
        delays[-1]=round(delays[-1]+longest-sum(delays),6)
        states[screen]=dict(frames=[dict(parts=cabinet(batch,art,screen,f)) for f in range(len(delays))],delays=delays)
        models.append(dict(type='cmu3DModel',id='CMU3DShop'+ref,label=ref,status='draft',referencePrototype=ref,
            sourcePrototypes=refs,referenceRsi=RSI,referenceState=screen,referenceDirection=0,sourceDirections=4,
            useEntityRotation=True,sourceSpriteOffset='0,0',parts=deepcopy(states[screen]['frames'][0]['parts']),
            spriteStates=states,description='Four painted elevations form one cabinet. The source clock controls the lit display. The wiring panel follows its own layer. Height is inferred.'))
    batch.credit(RSI,art.metadata[RSI])
    batch.write(models)


if __name__=='__main__':
    main()
