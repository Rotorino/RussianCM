"""Charred vehicle pileup. Build roof and side panels from contiguous source columns."""
import argparse
from itertools import groupby

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL=bm.WORLD_SOURCE/'cmu_map_pileups.yml'
OWNER='RMCCarPileup'
ART='_RMC14/Structures/vehicle_pileup.rsi'
STATE='car_pileup'
PREFIX='CMU3DMapWreckPile'


def geometry(image):
    # Orthographic u = 13.5 + 32 X, v = 73 - 32 Y - 16 Z.
    # The 123x82 source is centered at the authored (1.5, 1) offset.
    for x in range(123):
        if x<56:
            name,depth='Van',14
        elif x<77:
            name,depth='Cab',16
        else:
            name,depth='Truck bed',17
        car=12<=x<81
        border=42 if car else 48
        for label,t,b,reach in ((name,0,border,depth),('Sedan' if car else 'Scrap',border,66,10 if car else 8),
                                ('Debris',66,82,16)):
            for solid,run in groupby(range(t,b),key=lambda y:bool(image.getpixel((x,y))[3])):
                if not solid:
                    continue
                rows=list(run)
                start,end=rows[0],rows[-1]+1
                # Keep very short strips as low fragments on the ground.
                span=min(reach,max(1,len(rows)-1))
                split=start+span
                front=(73-end)/32
                rear=front+span/32
                height=max(.014,(end-split)/16)
                for roof,ys in ((True,range(start,split)),(False,range(split,end))):
                    for c,paint in groupby(ys,key=lambda y:image.getpixel((x,y))):
                        pixels=list(paint)
                        a,z=pixels[0],pixels[-1]+1
                        if roof:
                            low=[(x-13.5)/32,front+(split-z)/32,max(0,height-.014)]
                            high=[(x-12.5)/32,front+(split-a)/32,height]
                        else:
                            low=[(x-13.5)/32,front,(end-z)/16]
                            high=[(x-12.5)/32,rear,min(height-.014,(end-a)/16)]
                        yield part(f'{label} {x}.{a}',low,high,'#'+bytes(c).hex().upper())


def models():
    image=Sources().frame(ART,STATE)
    assert image.size==(123,82)
    parts=list(geometry(image))
    for offset in range(0,len(parts),128):
        index=offset//128
        yield dict(type='cmu3DModel',id=PREFIX+str(index),label=f'Pileup panel group {index}',status='draft',
                   referencePrototype=OWNER,sourcePrototypes=[OWNER] if not offset else [],
                   referenceRsi=ART,referenceState=STATE,sourceDirections=1,placement='floor',
                   useEntityRotation=True,parts=parts[offset:offset+128],
                   description='See SOURCES_MAP_PILEUPS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_pileups.py',list(models()),parser.parse_args().check)
