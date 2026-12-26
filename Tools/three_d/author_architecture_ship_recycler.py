"""Four directional stock recycler views, including both animated belt finishes."""
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='Structures/Machines/recycler.rsi'
IDS=['CMU3DShipRecycler'+d for d in ('South','North','East','West')]
BASE='recycler-o0'


def frame(batch,image,d):
    parts=[]
    def panel(label,l,t,r,b,depth):
        for x,y,x1,y1,crop in opaque_rects(image.crop((l,t,r,b))):
            parts.append(box(label,((l+x-16)*.028,-depth,(32-t-y1)/32),
                ((l+x1-16)*.028,.46,(32-t-y)/32),'#FFFFFF',
                surface=batch.surface(crop),surfaceAxis='XZ'))
    if d<2:
        top=3 if d==0 else 0
        if top:
            panel('Upper teeth',0,0,32,top,.12)
        panel('Casing',0,top,32,top+3,.41)
        panel('Vent' if d==0 else 'Service hatch',0,top+3,32,10,.39)
        panel('Hatch' if d==0 else 'Vent',0,10,32,17,.395)
        panel('Lip',0,17,32,21 if d==0 else 20,.46)
        edge=3 if d==0 else 4
        for x in (0,32-edge):
            panel('Post',x,21 if d==0 else 20,x+edge,31,.455)
        panel('Rollers',edge,21 if d==0 else 20,32-edge,31,.28)
        panel('Floor plate',0,31,32,32,.48)
    else:
        for l,r,label,depth in ((0,9,'Feed',.31),(9,17,'Vent',.425),(17,32,'Casing',.45)):
            if d==3:
                l,r=32-r,32-l
            panel(label,l,0,r,19,depth)
            panel('Base',l,19,r,32,.46)
    return dict(parts=parts)


def main():
    batch=SurfaceBatch('ship_recycler','ShipRecycler','CMU3DShipRecyclerArt')
    art=Sources()
    art.frame(SRC,BASE)
    batch.credit(SRC,art.metadata[SRC])
    models=[]
    for d,name in enumerate(IDS):
        states={}
        for entry in art.metadata[SRC]['states']:
            state=entry['name']
            delays=entry.get('delays',[[1]]*4)[d]
            states[state]=dict(delays=delays,frames=[
                frame(batch,art.frame(SRC,state,d,i),d) for i in range(len(delays))])
        models.append(dict(type='cmu3DModel',id=name,label=name[9:],status='draft',
            sourcePrototypes=['Recycler','CMURecycler'] if d==0 else [],referencePrototype='Recycler',
            referenceRsi=SRC,referenceState=BASE,referenceDirection=d,directionalModels=IDS,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
            sourceDirections=4,yawOffset=[0,-180,-90,90][d],placement='floor',
            parts=states[BASE]['frames'][0]['parts'],spriteStates=states,
            description='Inferred .896 width within the .98 square collision fixture clears the Hybrisa wall trim. Inferred one tile height and .18 recessed rollers under the lip.'))
    batch.write(models)


if __name__=='__main__':
    main()
