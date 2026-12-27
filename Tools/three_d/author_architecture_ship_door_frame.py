"""Open centre of an unfinished airlock assembly, in its saved construction state."""
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='_RMC14/Structures/Doors/airlock_assemblies.rsi'
ID='CMU3DShipAirlockAssembly'
REF='CMAirlockAssembly'


def main():
    art=Sources()
    batch=SurfaceBatch('ship_door_frame','ShipDoorFrame','CMU3DShipDoorFrameArt')
    im=art.frame(SRC,'as_0')
    batch.credit(SRC,art.metadata[SRC])
    parts=[]
    for l,r,d,label in ((0,1,.16,'Jamb'),(1,5,.177,'Stile'),(5,6,.16,'Channel'),
                        (6,16,.086,'Left leaf'),(16,26,.086,'Right leaf'),
                        (26,27,.16,'Channel'),(27,31,.177,'Stile'),(31,32,.16,'Jamb')):
        for x,t,x1,b,crop in opaque_rects(im.crop((l,0,r,32))):
            parts.append(box(label,((l+x-16)/32,-d,(32-b)*.0825),
                ((l+x1-16)/32,d,(32-t)*.0825),'#FFFFFF',
                surface=batch.surface(crop),surfaceAxis='XZ'))
    batch.write([dict(type='cmu3DModel',id=ID,label='Unfinished airlock assembly',status='draft',
        sourcePrototypes=[REF],referencePrototype=REF,referenceRsi=SRC,referenceState='as_0',
        sourceDirections=1,sourceSpriteOffset='0,0',useEntityRotation=True,sourceSpriteRotates=True,placement='floor',parts=parts,
        spriteStates={'as_0':dict(delays=[1],frames=[dict(parts=parts)])},
        description='Jamb depth .32 and height 2.64 inferred from the finished CMU3DSinglePersonalDoor. .172 leaf depth leaves the painted central opening clear. Only the saved assembly stage is represented.') ])


if __name__=='__main__':
    main()
