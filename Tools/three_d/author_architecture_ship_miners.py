"""The paired portable extractors have a static, top-facing stock grate."""
import numpy as np
from PIL import Image
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='Structures/Piping/Atmospherics/miners.rsi'
REFS=['CMUGasMinerNitrogenPortable','CMUGasMinerOxygenPortable']
ID='CMU3DShipPortableMiner'


def main():
    art=Sources()
    batch=SurfaceBatch('ship_miners','ShipMiners','CMU3DShipMinerArt')
    image=art.frame(SRC,'miner')
    batch.credit(SRC,art.metadata[SRC])
    pixels=np.array(image)
    y,x=np.indices((32,32))
    r2=(x-15.5)**2+(y-15.5)**2
    parts=[]
    for label,mask,top in [('Hub',r2<15,.085),('Intake',r2<35,.071),('Collar',r2<66,.119),
                           ('Field',r2<166,.091),('Casing',y<32,.112)]:
        region=pixels.copy()
        region[~mask]=0
        pixels[mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(region)):
            parts.append(box(label,((l-16)/37.5,(16-b)/37.5,0),((r-16)/37.5,(16-t)/37.5,top),
                '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
    assert len(parts)<=128,len(parts)
    batch.write([dict(type='cmu3DModel',id=ID,label='Portable extractor',status='draft',
        sourcePrototypes=REFS,referencePrototype=REFS[0],referenceRsi=SRC,referenceState='miner',
        sourceDirections=1,sourceSpriteRotates=True,useEntityRotation=True,sourceSpriteOffset='0,0',
        parts=parts,spriteStates={'miner':dict(delays=[1],frames=[dict(parts=parts)])},placement='floor',
        description='Stock floor intake with fixture radius .4. Concentric grate levels and .119 housing height inferred. Both portable variants use only the miner state.') ])


if __name__=='__main__':
    main()
