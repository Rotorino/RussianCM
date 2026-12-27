"""A single-layer noRot laptop split at the painted hinge."""
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='CMU14/Bosenmori/Exact/33f02f49f1f6a965daa2.rsi'
ID='CMU3DShipRequisitionLaptop'
REF='CMUBosenmoriExact52a504fb335e4b61'


def main():
    batch=SurfaceBatch('ship_laptop','ShipLaptop','CMU3DShipLaptopArt')
    art=Sources()
    image=art.frame(SRC,'source')
    assert image.getbbox()==(6,3,26,23)
    batch.credit(SRC,art.metadata[SRC])
    parts=[]
    for label,l,t,r,b,front in [('Top bezel',6,3,26,5,.14),('Left bezel',6,5,8,12,.14),
                ('Display',8,5,24,12,.147),('Right bezel',24,5,26,12,.14),
                ('LED strip',6,12,26,13,.14),('Hinge',6,13,26,14,.133)]:
        for x,y,x1,y1,crop in opaque_rects(image.crop((l,t,r,b))):
            parts.append(box(label,((x+l-16)/32,front,.05+(14-t-y1)/32),
                ((x1+l-16)/32,.17,.05+(14-t-y)/32),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
    for label,t,b,top in [('Function row',14,15,.05),('Keys',15,20,.054),('Palm rest',20,23,.048)]:
        for x,y,x1,y1,crop in opaque_rects(image.crop((0,t,32,b))):
            parts.append(box(label,((x-16)/32,(18.5-t-y1)/32,0),
                ((x1-16)/32,(18.5-t-y)/32,top),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
    batch.write([dict(type='cmu3DModel',id=ID,label='Bush requisition laptop',status='draft',
        sourcePrototypes=[REF],referencePrototype=REF,referenceRsi=SRC,referenceState='source',
        sourceDirections=1,sourceSpriteOffset='0,0',placement='surface',parts=parts,
        spriteStates={'source':dict(delays=[1],frames=[dict(parts=parts)])},
        description='Bush lower desk 394. The stock single noRot view stays south at the saved west transform. The inferred upright screen has a .007 tile inset. Keyboard rows follow the tabletop.') ])


if __name__=='__main__':
    main()
