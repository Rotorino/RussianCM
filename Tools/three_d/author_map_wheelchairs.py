"""Four stock wheelchair views, divided into contiguous blocks for the model part budget."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

ART='_RMC14/Structures/Furniture/chairs.rsi'
OWNER='RMCWheelchair'
PREFIX='CMU3DMapWheelchair'
IDS=[PREFIX+face for face in ('South','North','East','West')]
MODEL=bm.WORLD_SOURCE/'cmu_map_wheelchairs.yml'


def geometry(image,i):
    # Keep wheel rims separate from the backrest, seat and narrow connecting frame.
    base=image.getbbox()[3]
    if i<2:
        columns=(0,8,10,21,23,32)
        rows=(0,12,20,24,32)
    else:
        columns=(0,8,12,17,21,32) if i==2 else (0,11,15,20,24,32)
        rows=(0,12,17,22,32)
    for l,r in zip(columns,columns[1:]):
        for top,bottom in zip(rows,rows[1:]):
            if i<2:
                if l in (0,23):
                    label,front,rear='Wheel',-.15625,.34375
                elif top<20:
                    label,front,rear='Upright',.15625,.28125
                elif top==20:
                    label,front,rear='Seat',-.25,.25
                else:
                    label,front,rear='Footrest',-.3125,-.21875
                if i==1:
                    front,rear=-rear,-front
            else:
                axle=l if i==2 else 32-r
                if top==22 or top==17 and axle<17:
                    label,front,rear='Rim',-.3125,-.21875
                elif top<17:
                    label,front,rear='Handle',-.21875,.21875
                else:
                    label,front,rear='Cushion',-.21875,.21875
            for x,y,a,b,c in runs(image.crop((l,top,r,bottom)),l,top):
                yield part(f'{label} {x}.{y}',[(x-16)/32,front,(base-b)/32],
                           [(a-16)/32,rear,(base-y)/32],'#'+bytes(c).hex().upper())
                if label=='Rim':
                    if 17<=y<20 and 8<=axle<17:
                        yield part(f'Seat core {x}.{y}',[(x-16)/32,rear,(base-b)/32],
                                   [(a-16)/32,-rear,(base-y)/32],'#'+bytes(c).hex().upper())
                    yield part(f'Far rim {x}.{y}',[(x-16)/32,-rear,(base-b)/32],
                               [(a-16)/32,-front,(base-y)/32],'#'+bytes(c).hex().upper())


def models():
    src=Sources()
    for i,uid in enumerate(IDS):
        pieces=list(geometry(src.frame(ART,'wheelchair',i),i))
        for k in range(0,len(pieces),128):
            entry=dict(type='cmu3DModel',id=uid+(str(k//128) if k else ''),label='Wheelchair '+uid[len(PREFIX):],
                       status='draft',sourcePrototypes=[OWNER] if not i and not k else [],referencePrototype=OWNER,
                       referenceRsi=ART,referenceState='wheelchair',sourceDirections=4,referenceDirection=i,
                       parts=pieces[k:k+128],
                       description='See SOURCES_MAP_WHEELCHAIRS.md.')
            if not k:
                entry.update(directionalModels=IDS,yawOffset=RSI_YAW_OFFSET[i])
            yield entry


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_wheelchairs.py',list(models()),parser.parse_args().check)
