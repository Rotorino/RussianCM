"""Keep the four original air alarm faces upright on their respective walls."""
from PIL import Image
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='Structures/Wallmounts/air-alarm.rsi'
IDS=['CMU3DShipAirAlarm'+s for s in ('South','North','East','West')]


def upright(image,d):
    return image if not d else image.transpose([None,Image.Transpose.ROTATE_180,
        Image.Transpose.ROTATE_270,Image.Transpose.ROTATE_90][d])


def main():
    batch=SurfaceBatch('ship_air_alarm','ShipAirAlarm','CMU3DShipAirInk')
    art=Sources()
    art.frame(SRC,'base')
    batch.credit(SRC,art.metadata[SRC])
    models=[]
    for d,name in enumerate(IDS):
        body=upright(art.frame(SRC,'base',d),d)
        l,t,r,b=body.getbbox()
        assert r-l==23 and b-t in (11,12)
        def layer(state,image):
            parts=[]
            if state=='base':
                regions=[('Top',0,0,23,2,-.592),('Left',0,2,2,7,-.59),
                         ('Screen',2,2,21,7,-.58),('Right',21,2,23,7,-.59),
                         ('Sill',0,7,23,9,-.59),('Vent',0,9,23,b-t,-.554)]
            else:
                regions=[(state,0,0,23,b-t,-.598 if state=='panel' else -.583)]
            for label,x,y,x1,y1,front in regions:
                for a,c,e,f,crop in opaque_rects(image.crop((l+x,t+y,l+x1,t+y1))):
                    back=-.478 if state=='base' else front+.002
                    part=box(label,((x+a-11.5)/32,front,1.58-(y+f)/32),
                        ((x+e-11.5)/32,back,1.58-(y+c)/32),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ')
                    if state.startswith('alarm'):
                        part['unshaded']=True
                    parts.append(part)
            return parts
        shell=layer('base',body)
        states={'base':dict(delays=[1],frames=[dict(parts=shell)])}
        for state in ('alarm0','alarm1','alarm2','panel'):
            delays=next(e for e in art.metadata[SRC]['states'] if e['name']==state).get('delays',[[1]]*4)[d]
            states[state]=dict(delays=delays,frames=[dict(parts=shell+layer(state,upright(
                art.frame(SRC,state,d,i),d))) for i in range(len(delays))])
        models.append(dict(type='cmu3DModel',id=name,label=name[9:],status='draft',
            referencePrototype='AirAlarm',sourcePrototypes=['AirAlarm'] if not d else [],
            sourceDirections=4,referenceRsi=SRC,referenceState='base',referenceDirection=d,directionalModels=IDS,
            sourceSpriteOffset='0,-0.25',sourceSpriteRotates=True,useEntityRotation=True,
            parts=shell,spriteStates=states,placement='floor',
            description='Fastened to the saved wall face at .478. Inferred 1.58 top edge and .114 case depth. Saved view assumes normal indicator. Live layers own power, alarm timing and panel visibility.'))
    batch.write(models)


if __name__=='__main__':
    main()
