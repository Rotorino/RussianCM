"""Riptide and Almayer basket beds, desktop indicators and wall monitors."""
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

BASKET='Structures/Furniture/furniture.rsi'
PANEL='_RMC14/Structures/monitors.rsi'
MONITOR='_RMC14/Structures/hybrisa_computer_props.rsi'


def basket(batch,image):
    result=[]
    for y in range(15,30):
        x=2
        while x<30:
            pixel=image.getpixel((x,y))
            if not pixel[3]:
                x+=1
                continue
            cushion=pixel[0]>=192
            right=x+1
            while right<30:
                p=image.getpixel((right,y))
                if not p[3] or (p[0]>=192)!=cushion:
                    break
                right+=1
            height=.104 if cushion else .139 if y>=27 else .216
            result.append(box('Pad' if cushion else 'Woven rim',((x-16)/32,(21.5-y)/20,0),
                              ((right-16)/32,(22.5-y)/20,height),'#FFFFFF',
                              surface=batch.surface(image.crop((x,y,right,y+1))),surfaceAxis='XY'))
            x=right
    return result


def indicator(batch,image):
    parts=[]
    for name,l,t,r,b,h in [('Lamp panel',12,13,19,16,.094),('Left housing',9,13,12,16,.116),
            ('Right housing',19,13,22,16,.116),('Top',9,11,22,13,.116),('Lower',9,16,22,21,.116)]:
        for x,y,x1,y1,patch in opaque_rects(image.crop((l,t,r,b))):
            parts.append(box(name,((x+l-16)/32,(16-t-y1)/32,0),((x1+l-16)/32,(16-t-y)/32,h),
                             '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XY'))
    return parts


def screen(batch,image):
    parts=[]
    for name,l,t,r,b,front in [('Glass',6,9,26,23,-.572),('Top bezel',3,4,29,9,-.596),
        ('Left rail',3,9,6,23,-.596),('Right rail',26,9,29,23,-.596),('Base',3,23,29,28,-.596)]:
        for x,y,x1,y1,patch in opaque_rects(image.crop((l,t,r,b))):
            parts.append(box(name,((x+l-16)/32,front,1.62+(16-t-y1)/32),((x1+l-16)/32,-.478,1.62+(16-t-y)/32),
                             '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
    return parts


def main():
    batch=StagedBatch('ship_furnishings','ShipFurnishings','CMU3DShipFurnishingArt')
    art=Sources()
    models=[]
    for ref,name,rsi,poses,fn,note in [
        ('DogBed','Basket',BASKET,['dogbed'],basket,'Woven rim with a lowered front and recessed pad. Inferred .75 tile depth.'),
        ('RMCKeycardDevice','DeskIndicator',PANEL,['auth_off','auth_on'],indicator,'Four saved table centers. Inferred .116 depth with .022 recessed lamp face.'),
        ('RMCTelescreen','Telescreen',MONITOR,['telescreen'],screen,'Wall display with .024 recessed glass at inferred height 1.62.')]:
        art.frame(rsi,poses[0])
        batch.credit(rsi,art.metadata[rsi])
        states={}
        for state in poses:
            delays=next(s for s in art.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            states[state]=dict(delays=delays,frames=[dict(parts=fn(batch,art.frame(rsi,state,0,i))) for i in range(len(delays))])
        models.append(dict(type='cmu3DModel',id='CMU3DShip'+name,label=name,status='draft',
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=rsi,referenceState=poses[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=fn!=basket,useEntityRotation=fn!=basket,
            placement='surface' if fn==indicator else 'floor',description=note,
            parts=states[poses[0]]['frames'][0]['parts'],spriteStates=states))
    batch.write(models)


if __name__=='__main__':
    main()
