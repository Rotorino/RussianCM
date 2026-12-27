"""Stock ship lockers. Shelf rows come from each department's exposed base layer."""
import math
from architecture_surface_batch import SurfaceBatch
from author_map_engineering_locker import locker
from author_redux_coverage import Sources,part
from wooden_cabinet_states import SHIP_LOCKERS

SHELVES={'Cargo':(12,), 'CMO':(7,), 'CMP':(13,), 'Commander':(12,), 'Pilot':(), 'QM':(18,21), 'Staff':()}


class CabinetArt(SurfaceBatch):
    def crop(self,name,image,rect):
        return self.surface(image.crop(rect))


def safe(batch,art,rsi):
    base=art.frame(rsi,'base')
    door=art.frame(rsi,'closed')
    opened=art.frame(rsi,'open')
    def panel(label,image,rect,front,back):
        l,t,r,b=rect
        return part(label,[(l-16)/32,front,(31-b)/20],[(r-16)/32,back,(31-t)/20],
                    '#FFFFFF',surface=batch.surface(image.crop(rect)),surfaceAxis='XZ')
    body=[panel(label,base,rect,front,.425) for label,rect,front in (
        ('Upper drawer',(4,0,28,11),-.419),('Left jamb',(4,11,6,28),-.419),
        ('Right jamb',(26,11,28,28),-.419),('Sill',(4,28,28,31),-.419),
        ('Recess',(6,11,26,28),.394))]
    closed=body+[panel('Vault door',door,door.getbbox(),-.458,-.419)]
    leaf=body.copy()
    for x in range(8):
        _,top,_,bottom=opened.crop((x,0,x+1,32)).getbbox()
        # The safe opens to the left. Undo the source's painted perspective drop.
        if x>=6:
            # Two flange columns remain on the hinge side, including their cutout.
            leaf.append(panel('Hinge',opened,(x,top,x+1,bottom),-.44,-.419))
            continue
        width=20/32/6
        run=(5.5-x)*width
        cx=(x-15.5)/32
        cy=-.43-run*math.sqrt(.91)
        leaf.append(part('Open door', [cx-width/2,cy-.009,(18-bottom+top)/20],[cx+width/2,cy+.009,.9],
                         '#FFFFFF',surface=batch.crop('safe',opened,(x,top,x+1,bottom)),
                         surfaceAxis='XZ',yaw=math.degrees(math.acos(.3))))
    return dict(parts=closed,spriteStates={s:dict(frames=[dict(parts=p)],delays=[1])
                for s,p in [('locked',closed),('unlocked',closed),('open',leaf)]})


def main():
    batch=CabinetArt('ship_lockers','ShipLockers','CMU3DShipLockerArt')
    art=Sources()
    models=[]
    for name,rsi in SHIP_LOCKERS.items():
        kind=name.removeprefix('CMU3DShipLocker')
        image=art.frame(rsi,'base')
        batch.credit(rsi,art.metadata[rsi])
        refs=['CMLocker'+kind]
        if kind=='CommanderSecure':
            refs.append(refs[0]+'Filled')
            for state in ('locked','unlocked'):
                assert not art.frame(rsi,state).getbbox()
            model=safe(batch,art,rsi)
            # Keep the vault inside the handrails. The .50 leaf opens toward
            # the rack, with both hinge flanges remaining at the jamb.
            pieces=[*model['parts'],*model['spriteStates']['open']['frames'][0]['parts']]
            for piece in {id(p):p for p in pieces}.values():
                for endpoint in ('min','max'):
                    pos=piece[endpoint]
                    pos[0]=pos[0]*.8+.11
                    if piece['label']=='Open door':
                        pos[1]=.033+(pos[1]+.43)*.8
                    else:
                        pos[1]=.044+(pos[1]+.419)*.45
                    pos[:]=[round(x,7) for x in pos]
            detail='Transparent lock layers. Inferred .60 width, .397 depth and 1.55 height with .11 rightward case setback for the left-hand hinge at the rail.'
        else:
            model=locker(batch,rsi,SHELVES[kind])
            if kind=='Cargo':
                for label,rect in [('Divider',(14,13,15,27)),('Short shelf',(10,19,14,20))]:
                    l,t,r,b=rect
                    for pose in model['spriteStates'].values():
                        pose['frames'][0]['parts'].append(part(label,[(l-16)/32,-.408,(30-b)/17],
                            [(r-16)/32,.42,(30-t)/17],'#FFFFFF',surface=batch.surface(image.crop(rect)),surfaceAxis='XZ'))
            # Preserve the original leaf width. Fit the chassis between the
            # rear wall APC and the stair, table or wall in front of the bay.
            pieces=[p for pose in model['spriteStates'].values() for p in pose['frames'][0]['parts']]
            for piece in {id(p):p for p in pieces}.values():
                for endpoint in ('min','max'):
                    pos=piece[endpoint]
                    pos[1]=round(pos[1]+.32 if piece['label']=='Open door' else -.11+(pos[1]+.43)*.45,7)
            detail='Inferred .41 deep shell and 17 source rows per vertical tile. Shelf rows '+str(SHELVES[kind])+'.'
        model.update(type='cmu3DModel',id=name,label=kind+' locker',status='draft',sourcePrototypes=refs,
                     referencePrototype=refs[0],referenceRsi=rsi,referenceState='locked',sourceDirections=1,
                     sourceSpriteOffset='0,0',description=detail+' Projected open leaf width sets hinge angle.')
        # Engine Vector3 fields use comma-separated scalars, including aliased parts.
        for pose in model['spriteStates'].values():
            for piece in pose['frames'][0]['parts']:
                for key in ('min','max'):
                    if not isinstance(piece[key],str):
                        piece[key]=', '.join(map(str,piece[key]))
        models.append(model)
    batch.write(models)


if __name__=='__main__':
    main()
