"""Unoccupied P-5200 work loader, authored in the four original views."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_map_unary_vents import DIRECTIONS
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

MODEL = bm.WORLD_SOURCE / 'cmu_map_blueloader.yml'
ART = '_RMC14/Objects/power_loader.rsi'
OWNER = 'RMCMechPowerLoaderBlue'
STATE = 'powerloader_open_ft'
PREFIX = 'CMU3DMapBlueLoader'


def castings(d):
    # Coordinates in the front view and the right profile. Depth changes
    # at the shoulder bearings, pivot joints and the ends of the two forks.
    if d < 2:
        yield 'Beacon', (20,16,43,21), -.081,.073
        for l,r in [(20,26),(26,37),(37,43)]:
            yield 'Mast' if l!=26 else 'Seat', (l,21,r,36), -.155 if l!=26 else -.09,.30
        yield 'Waist',(22,36,41,41),-.189,.226
        yield 'Strut',(22,41,41,49),-.172,.173
        yield 'Shin',(22,49,41,57),-.205,.218
        yield 'Foot',(22,57,41,62),-.344,.189
        for l,r,front,back in [(0,9,-.885,-.703),(9,14,-.794,-.387),
                               (14,19,-.464,-.099),(19,22,-.153,.138)]:
            for a,b in [(l,r),(63-r,63-l)]:
                yield 'Manipulator',(a,36,b,46),front,back
                yield 'Hinge',(a,46,b,49),-.885,back
                yield 'Tine',(a,49,b,62),-.885,-.740
        for l,r in [(0,20),(43,63)]:
            yield 'Joint',(l,16,r,36),-.124,.155
    else:
        for label,l,t,r,b,f,k in [
            ('Pack',21,16,26,44,-.206,.206), ('Mast',26,16,34,44,-.335,.335),
            ('Seat',34,16,39,34,-.211,.211), ('Canopy',39,16,61,33,-.122,.122),
            ('Clamp crown',39,33,61,34,-.788,-.417),
            ('Leg',21,44,34,59,-.248,.248), ('Foot',21,59,37,64,-.227,.227),
            ('Elbow',34,34,42,49,-.504,.042), ('Clamp',42,34,61,49,-.788,-.417),
            ('Pivot',34,49,42,59,-.478,-.193), ('Fork',42,49,61,64,-.663,-.412),
            ('Tip',37,59,42,64,-.644,-.381)]:
            yield label, (l,t,r,b) if d==2 else (64-r,t,64-l,b),f,k


def parts(image,d):
    floor=image.getbbox()[3]
    count=0
    for name,box,front,back in castings(d):
        if d==1:
            front,back=-back,-front
        for x,y,r,b,c in runs(image.crop(box),*box[:2]):
            count+=(r-x)*(b-y)
            yield part(f'{name} {x}.{y}',[(x-32)/32,front,(floor-b)/32],
                       [(r-32)/32,back,(floor-y)/32],'#%02X%02X%02X'%c[:3])
    assert count==image.getchannel('A').histogram()[255]
    # Profile fork reaches row 63. Two tread lugs ground the row-61 boot.
    if d>=2:
        for left in (27,35):
            x=left if d==2 else 62-left
            yield part(f'Tread {x}',[(x-32)/32,-.213,0],[(x-30)/32,.213,.0625],
                       '#%02X%02X%02X'%image.getpixel((x,61))[:3])


def models():
    src=Sources()
    for d,facing in enumerate(DIRECTIONS):
        blocks=list(parts(src.frame(ART,STATE,d),d))
        for k in range(6):
            ids=[PREFIX+str(k)+view for view in DIRECTIONS]
            yield dict(type='cmu3DModel',id=ids[d],status='draft',label=f'P-5200 {facing} section {k}',
                       sourcePrototypes=[OWNER] if not d and not k else [],referencePrototype=OWNER,
                       referenceRsi=ART,referenceState=STATE,referenceDirection=d,sourceDirections=4,
                       directionalModels=ids,useEntityRotation=True,yawOffset=RSI_YAW_OFFSET[d],
                       placement='floor',parts=blocks[k*len(blocks)//6:(k+1)*len(blocks)//6],
                       description='See SOURCES_MAP_BLUELOADER.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_blueloader.py',list(models()),parser.parse_args().check)
