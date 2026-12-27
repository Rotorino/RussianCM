# CMU14
"""Countertop drink machines. Reconstruct the four independent RSI profiles."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

MODEL = bm.WORLD_SOURCE / 'cmu_map_bartaps.yml'
PREFIX = 'CMU3DMapBarTap'
ART = 'Structures/smalldispensers.rsi'
OWNERS = {'soda': 'SodaDispenser', 'booze': 'BoozeDispenser'}
FACES = ('South','North','East','West')
COUNT = 3


def geometry(image, direction):
    floor = image.getbbox()[3]
    if direction < 2:
        # The north print places the valves above the back plate.
        regions = [
            ('Tray',(11,27,37,30),-.305,.255),
            ('Rail',(11,13,13,27),-.267,.255),
            ('Rail',(35,13,37,27),-.267,.255),
            ('Controls',(13,13,35,21),-.243,.245),
            ('Recess',(13,21,35,27),-.174,.245),
            ('Hood',(11,0,37,13),-.28,.25),
        ]
        if direction==1:
            regions = [
                ('Rear foot',(11,27,37,30),-.24,.28),
                ('Back panel',(11,19,37,27),-.213,.201),
                ('Rear rail',(11,14,37,19),-.255,.242),
                ('Valve rail',(11,0,37,14),-.253,.302),
            ]
    else:
        regions = [
            ('Side base',(11,28,37,32),-.35,.35),
            ('End housing',(11,11,37,28),-.32,.32),
            ('Upper ledge',(11,8,37,11),-.36,.36),
            ('Hood',(11,0,37,8),-.34,.34),
        ]
    for label,rect,front,rear in regions:
        for x,y,r,b,color in runs(image.crop(rect),*rect[:2]):
            assert color[3]==255
            # The end-on plinth rests on two bearing strips. Its underside
            # clears the raised details on the steel counter between them.
            low=(floor-b)/32
            if direction>=2 and b==floor:
                low=.005
                for a,c in ((front,front+.08),(rear-.08,rear)):
                    yield part('Pad',[(x-24)/32,a,0],[(r-24)/32,c,low],
                               '#'+bytes(color).hex().upper())
            yield part(label,[(x-24)/32,front,low],[(r-24)/32,rear,(floor-y)/32],
                       '#'+bytes(color).hex().upper())


def models():
    source=Sources()
    for state,owner in OWNERS.items():
        for i,face in enumerate(FACES):
            frame=list(geometry(source.frame(ART,state,i),i))
            assert len(frame)<=128*COUNT
            for k in range(COUNT):
                ids=[PREFIX+state.title()+f+str(k) for f in FACES]
                parts=frame[k*len(frame)//COUNT:(k+1)*len(frame)//COUNT]
                yield dict(type='cmu3DModel',id=ids[i],label=state.title()+' dispenser '+face+str(k),
                           status='draft',sourcePrototypes=[owner] if not i and not k else [],
                           referencePrototype=owner,referenceRsi=ART,referenceState=state,
                           sourceDirections=4,referenceDirection=i,directionalModels=ids,
                           sourceSpriteRotates=True,useEntityRotation=True,sourceSpriteOffset='0,0',
                           yawOffset=RSI_YAW_OFFSET[i],placement='surface',parts=parts,
                           spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                           description='See SOURCES_MAP_BARTAPS.md.')


def controller_clearance(item, instances, records):
    from math import sin
    if item.get('sourceDirection') != 3:
        return 0
    parent = records[item['id']]['components']['Transform'].get('parent')
    for peer in instances:
        if (peer.get('matchKind')=='exact' and peer.get('modelId')=='CMU3DWallAPC' and
                peer['position']==item['position'] and
                records[peer['id']]['components']['Transform'].get('parent')==parent and
                sin(peer.get('renderYaw',peer['yaw'])-item.get('renderYaw',0))>.99999):
            # Right edge .40625, controller inner face .305 and a .002 gap.
            return -.10325
    return 0


def assemble(instances, library, variants, records):
    from placement import vector
    for item in instances:
        uid=item.get('modelId') or ''
        if not uid.startswith(PREFIX):
            continue
        state=item.get('spriteState')
        owner=OWNERS.get(state)
        group=[library.get(uid[:-1]+str(i),{}) for i in range(COUNT)]
        if (item.get('matchKind')!='exact' or item.get('prototype')!=owner or not uid.endswith('0') or
                any(p.get('referencePrototype')!=owner or p.get('referenceRsi')!=ART or
                    p.get('referenceDirection')!=item.get('sourceDirection') or
                    state not in p.get('spriteStates',{}) for p in group)):
            item.update(modelId=None,baseModelId=uid,modelStatus=None,matchKind='unmapped',
                        unsupportedState='Missing tap section or unknown display')
            continue
        key=uid+':'+state+':0'
        variants[key]=[part for p in group for part in p['spriteStates'][state]['frames'][0]['parts']]
        dx=controller_clearance(item,instances,records)
        if dx:
            def moved(corner):
                x,y,z=vector(corner)
                return [x+dx,y,z]
            variants[key+':apc']=[dict(p,min=moved(p['min']),max=moved(p['max'])) for p in variants[key]]
            key+=':apc'
        item['geometryKey']=key


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_bartaps.py',models(),parser.parse_args().check)
