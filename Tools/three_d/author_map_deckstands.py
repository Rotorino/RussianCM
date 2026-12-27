# CMU14
"""Freestanding dispensers with fixed and cyclic source prints."""
import argparse
from copy import deepcopy
from math import sqrt

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch


MODEL = bm.WORLD_SOURCE/'cmu_map_deckstands.yml'
PREFIX = 'CMU3DMapDeckStand'
FAMILIES = {
    'Eva': ('VendingMachineTankDispenserEVA','Structures/Machines/VendingMachines/tankdispenser.rsi','dispenser',3),
    'Chem': ('ChemDispenser','Structures/dispensers.rsi','industrial-working',3),
}


def profiles(family):
    # The left column follows a round barrel with raised retaining bands.
    # Split the cabinet into the header, surround, inset controls and sill.
    eva = family=='Eva'
    start, end = (2,12) if eva else (4,15)
    intervals = (0,8,10,18,20,24,26,31) if eva else (0,5,14,16,26,28,31)
    for x in range(start,end):
        radius = (end-start)/64
        half = sqrt(radius**2-((x+.5-(start+end)/2)/32)**2)
        for j,(t,b) in enumerate(zip(intervals,intervals[1:])):
            band = j%2
            depth = half+.012*band
            yield 'Band' if band else 'Barrel', (x,t,x+1,b), -.04-depth,-.04+depth
    right = 30 if eva else 27
    split = 12 if eva else 9
    yield 'Head',(end,0,right,split),-.285,.29
    yield 'Left rail',(end,split,end+2,28),-.30,.29
    yield 'Right rail',(right-2,split,right,28),-.30,.29
    yield 'Control recess',(end+2,split,right-2,28),-.255,.29
    yield 'Plinth',(end,28,right,31),-.31,.29


def geometry(family, image):
    for label,rect,front,rear in profiles(family):
        for l,t,r,b,color in runs(image.crop(rect),*rect[:2]):
            assert color[3]==255
            yield part(label,[(l-16)/32,front,-.01 if b==31 else (31-b)/24],
                       [(r-16)/32,rear,(31-t)/24],'#'+bytes(color).hex().upper())


def models():
    source=Sources()
    for family,(owner,art,state,count) in FAMILIES.items():
        source.frame(art,state)
        meta=next(m for m in source.metadata[art]['states'] if m['name']==state)
        delays=meta.get('delays',[[1]])[0]
        frames=[list(geometry(family,source.frame(art,state,frame=j))) for j in range(len(delays))]
        assert max(map(len,frames))<=128*count, (family,list(map(len,frames)))
        for i in range(count):
            split=[dict(parts=p[len(p)*i//count:len(p)*(i+1)//count])for p in frames]
            yield dict(type='cmu3DModel',id=PREFIX+family+str(i),label=family+' dispenser '+str(i),
                       status='draft',sourcePrototypes=[owner] if i==0 else [],referencePrototype=owner,
                       referenceRsi=art,referenceState=state,sourceDirections=1,sourceSpriteOffset='0,0',
                       sourceSpriteRotates=True,useEntityRotation=True,parts=deepcopy(split[0]['parts']),
                       spriteStates={state:dict(frames=split,delays=delays)},
                       description='See SOURCES_MAP_DECKSTANDS.md.')


def frame_parts(library, family, frame):
    owner,art,state,count=FAMILIES[family]
    result=[]
    for index in range(count):
        model=library.get(PREFIX+family+str(index),{})
        frames=model.get('spriteStates',{}).get(state,{}).get('frames',[])
        if (model.get('referencePrototype')!=owner or model.get('referenceRsi')!=art or
                not 0<=frame<len(frames)):
            return None
        result.extend(frames[frame]['parts'])
    return result


def assemble(instances,library,variants):
    for item in instances:
        uid=item.get('modelId') or ''
        if not uid.startswith(PREFIX):
            continue
        family=uid[len(PREFIX):-1]
        owner,art,state,count=FAMILIES[family]
        parts=frame_parts(library,family,0)
        if (not parts or item.get('matchKind')!='exact' or item.get('prototype')!=owner or
                item.get('spriteState')!=state or uid[-1]!='0'):
            item.update(baseModelId=uid,modelId=None,modelStatus=None,matchKind='unmapped',
                        unsupportedState='Unverified dispenser or missing section')
            continue
        item['geometryKey']=uid+':'+state+':0'
        variants[item['geometryKey']]=parts


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_deckstands.py',models(),parser.parse_args().check)
