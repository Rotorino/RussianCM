"""Stock computer screens and wall panels, composited per source direction."""
from PIL import Image
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

TV='ComputerTelevision'
WALL='WallmountTelevisionFrame'
BANK='RMCMultiMonitorMedium'
BANK_IDS=['CMU3DShipVideoBank'+face for face in ('South','North','East','West')]
SETS={
    TV:(['CMU3DShipWoodTelevision'],'Structures/Machines/computers.rsi','television','detective_television'),
    WALL:(['CMU3DShipWallTelevision'],'Structures/Wallmounts/flatscreentv.rsi','television_wall','television_wallscreen'),
    BANK:(BANK_IDS,'_RMC14/Structures/hybrisa_computer_props.rsi','multimonitormedium_off','multimonitormedium_on'),
}


def parts(batch,image,ref,d):
    result=[]
    def add(name,l,t,r,b,front,back):
        narrow=ref==BANK and d==2
        mid=14.5 if narrow else image.width/2
        pitch=1/40 if narrow else 1/32
        base=29/32 if ref==TV else 2.12
        for x,y,x1,y1,patch in opaque_rects(image.crop((l,t,r,b))):
            result.append(box(name,((l+x-mid)*pitch,front,base-(t+y1)/32),
                ((l+x1-mid)*pitch,back,base-(t+y)/32),'#FFFFFF',
                surface=batch.surface(patch),surfaceAxis='XZ'))
    if ref==TV:
        add('Aerial',0,0,32,2,.066,.099)
        add('Top cover',0,2,32,9,-.189,.22)
        add('Top rail',4,9,28,12,-.227,.22)
        add('Left rail',4,12,8,22,-.227,.22)
        add('CRT',8,12,19,22,-.202,.22)
        add('Right rail',19,12,21,22,-.227,.22)
        add('Selector',21,12,25,22,-.25,.22)
        add('End',25,12,28,22,-.227,.22)
        add('Sill',4,22,28,26,-.227,.22)
        add('Feet',4,26,28,29,-.19,.19)
    else:
        l,t,r,b=(11,8,53,24) if ref==WALL else (3,8,26,25)
        w=image.width
        add('Upper frame',0,0,w,t,-.61,-.478)
        add('Left',0,t,l,b,-.61,-.478)
        add('Glass',l,t,r,b,-.59,-.478)
        add('Right',r,t,w,b,-.61,-.478)
        add('Sill',0,b,w,28,-.61,-.478)
        if ref==BANK:
            add('Console keys',0,28,w,32,-.64,-.478)
    return result


def main():
    batch=StagedBatch('ship_televisions','ShipTelevisions','CMU3DShipVideoArt')
    art=Sources()
    models=[]
    for ref,(names,src,base,screen) in SETS.items():
        art.frame(src,base)
        meta=art.metadata[src]
        batch.credit(src,meta)
        for d,name in enumerate(names):
            states={}
            shell=art.frame(src,base,d)
            for state in (base,screen):
                timing=next(s for s in meta['states'] if s['name']==state).get('delays',[[1]]*len(names))[d]
                frames=[]
                for i in range(len(timing)):
                    image=shell if state==base else Image.alpha_composite(shell,art.frame(src,state,d,i))
                    frames.append(dict(parts=parts(batch,image,ref,d)))
                states[state]=dict(delays=timing,frames=frames)
            model=dict(type='cmu3DModel',id=name,label=name[9:],status='draft',
                referenceRsi=src,referenceState=base,sourcePrototypes=[] if d else [ref],referencePrototype=ref,
                sourceDirections=len(names),sourceSpriteRotates=ref!=TV,useEntityRotation=ref!=TV,
                placement='surface' if ref==TV else 'floor',sourceSpriteOffset='0,0',
                parts=states[base]['frames'][0]['parts'],spriteStates=states,
                description='Wooden case with inferred .47 tile depth, recessed CRT and selector.' if ref==TV else
                'Stock display at inferred 1.62 tile center, .132 tile frame to the .478 wall face and .020 inset glass.')
            if ref==BANK:
                model.update(referenceDirection=d,directionalModels=names,yawOffset=-90 if d==2 else 0)
                if d==2:
                    model['description']+=' East palette faces the south workstation row with inferred .725 tile width between panes. Ribbed trim advances the back from .478 to .580.'
            models.append(model)
    batch.write(models)


if __name__=='__main__':
    main()
