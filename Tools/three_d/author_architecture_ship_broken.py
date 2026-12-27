"""Broken tripod with its shortened mast, exposed leads and split floor shoes."""
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='_RMC14/Objects/Misc/Lights/floodlightbig.rsi'
ID='CMU3DShipBrokenFloodlight'
REF='AU14FloodlightBroken'


def main():
    batch=SurfaceBatch('ship_broken','ShipBrokenLamp','CMU3DShipBrokenArt')
    art=Sources()
    image=art.frame(SRC,'broken')
    assert image.getbbox()==(2,16,29,62)
    batch.credit(SRC,art.metadata[SRC])
    parts=[]
    for label,l,t,r,b,front,back in [('Frame',0,16,32,22,-.097,.1),('Left cheek',0,22,9,37,-.14,.09),
            ('Cracked optics',9,22,22,34,-.119,.094),('Right cheek',22,22,32,37,-.146,.09),
            ('Socket',9,34,22,37,-.084,.084),('Post',0,37,18,43,-.058,.058),
            ('Leads',18,37,32,43,-.018,.012),('Pivot',0,43,32,45,-.078,.078)]:
        for x,y,x1,y1,crop in opaque_rects(image.crop((l,t,r,b))):
            parts.append(box(label,((x+l-16)/32,front,.12+(45-t-y1)/24),
                ((x1+l-16)/32,back,.12+(45-t-y)/24),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
    for label,l,t,r,b,bottom,top in [('Hub',11,45,20,52,.025,.12),
            ('Outer bevel',0,45,3,52,.025,.086),('Left toe',3,45,6,52,0,.086),('Left leg',6,45,11,52,.025,.085),
            ('Right toe',25,45,32,52,0,.086),('Right leg',20,45,25,52,.025,.085),
            ('Forward leg',0,52,32,58,.025,.085),('Forward toe',0,58,32,62,0,.086)]:
        for x,y,x1,y1,crop in opaque_rects(image.crop((l,t,r,b))):
            parts.append(box(label,((x+l-16)/32,(48.5-t-y1)/32,bottom),
                ((x1+l-16)/32,(48.5-t-y)/32,top),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
    batch.write([dict(type='cmu3DModel',id=ID,label='Broken tripod floodlight',status='draft',
        sourcePrototypes=[REF],referencePrototype=REF,referenceRsi=SRC,referenceState='broken',
        sourceDirections=1,sourceSpriteOffset='0,0.5',placement='floor',parts=parts,
        spriteStates={'broken':dict(delays=[1],frames=[dict(parts=parts)])},
        description='Stock noRot unlit broken head. Half-tile image offset accounts for the tall sheet. Inferred .246 deep housing and 1.328 height above the three floor contacts.') ])


if __name__=='__main__':
    main()
