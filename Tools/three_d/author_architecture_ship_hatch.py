"""The ARV save selects west, unlike the transparent south and north views."""
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

ID='CMU3DShipArvExitWest'
REF='VehicleTankExitHatch'
SRC='_RMC14/Structures/Vehicles/Interiors/tank.rsi'


def main():
    art=Sources()
    batch=SurfaceBatch('ship_hatch','ShipArvExit','CMU3DShipArvExitArt')
    faces=[art.frame(SRC,'hatch',d) for d in range(4)]
    assert [im.getbbox() for im in faces]==[None,None,(26,2,32,30),(0,2,6,30)]
    batch.credit(SRC,art.metadata[SRC])
    parts=[]
    for label,l,r,h in [('Sill',0,1,.046),('Strip',1,3,.038),('Seam',3,4,.046),('Step',4,6,.022)]:
        for x,t,x1,b,crop in opaque_rects(faces[3].crop((l,0,r,32))):
            parts.append(box(label,((l+x-16)/32,(16-b)/32,0),((l+x1-16)/32,(16-t)/32,h),
                             '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
    batch.write([dict(type='cmu3DModel',id=ID,label='ARV exit threshold',status='draft',
        sourcePrototypes=[REF],referencePrototype=REF,referenceRsi=SRC,referenceState='hatch',
        sourceDirections=4,referenceDirection=3,directionalModels=['','','',ID],useEntityRotation=True,
        yawOffset=90,placement='floor',parts=parts,
        description='ARV UID 33 has 128 visible pixels on the west edge. Inferred .046 threshold height preserves the open exit. Other facings remain stock.') ])


if __name__=='__main__':
    main()
