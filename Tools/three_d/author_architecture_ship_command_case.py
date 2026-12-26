"""Stock command cabinet above its saved bookcase or platform."""
from math import cos, radians, sin
from PIL import Image
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_ship_hulls import box
from wooden_cabinet_states import COMMAND_CASE

RSI='_RMC14/Structures/Wallmounts/cmdcabinet.rsi'


def main():
    batch=StagedBatch('ship_command_case','ShipCommandCase','CMU3DShipCommandCaseArt')
    art=Sources()
    base=art.frame(RSI,'base')
    batch.credit(RSI,art.metadata[RSI])
    def panel(label,im,rect,near,far):
        l,t,r,b=rect
        return box(label,((l-16)/32,near,1.62+(25-b)/32),((r-16)/32,far,1.62+(25-t)/32),
                   '#FFFFFF',surface=batch.surface(im.crop(rect)),surfaceAxis='XZ')
    case=[panel(name,base,rect,front,-.478) for name,rect,front in (
        ('Crown',(7,7,25,11),-.64),('Port jamb',(7,11,10,23),-.64),
        ('Starboard jamb',(22,11,25,23),-.64),('Sill',(7,23,25,25),-.64),
        ('Shelf',(10,15,22,17),-.636),('Lower shelf',(10,21,22,23),-.636),
        ('Upper recess',(10,11,22,15),-.516),('Lower recess',(10,17,22,21),-.516))]
    poses={}
    for state in ('locked','unlocked','open'):
        parts=case.copy()
        if state=='open':
            leaf=art.frame(RSI,'open')
            # Undo the oblique drop per source column, then hinge the whole rigid leaf.
            face=Image.new('RGBA',(7,15))
            for col in range(7):
                strip=leaf.crop((1+col,0,2+col,32))
                face.paste(strip.crop(strip.getbbox()).resize((1,15),Image.Resampling.NEAREST),(col,0))
            center=-.64-.28125*sin(radians(72))-.012*cos(radians(72))
            parts.append(box('Open door',(-.65,center-.012,1.62),(-.0875,center+.012,1.62+15/32),'#FFFFFF',
                surface=batch.surface(face),surfaceAxis='XZ',yaw=72))
        else:
            door=Image.alpha_composite(art.frame(RSI,'closed'),art.frame(RSI,state))
            parts.append(panel('Door',door,(7,10,25,25),-.665,-.64))
        poses[state]=dict(delays=[1],frames=[dict(parts=parts)])
    refs=['CMLockerCMDCabinet','CMLockerCMDCabinetFilled']
    batch.write([dict(type='cmu3DModel',id=COMMAND_CASE,label='Command tablet wall cabinet',status='draft',
        referencePrototype=refs[0],sourcePrototypes=refs,referenceRsi=RSI,referenceState='locked',
        sourceDirections=1,sourceSpriteOffset='0,0',parts=poses['locked']['frames'][0]['parts'],spriteStates=poses,
        description='Wall cabinet with source lock indicator, two recessed shelves and a left hinge. Inferred .187 tile depth to the .478 wall face, 1.62 sill and 72 degree leaf above the bookcase. Contents remain occluded as saved.')])


if __name__=='__main__':
    main()
