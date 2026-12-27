# CMU14
"""Keep the stock status cycle synchronized across the wide vent housing."""
from author_map_ventunits import EDGES, OWNER, PREFIX, STATE


def assemble(instances,library,variants):
    for e in instances:
        if e.get('modelId')!=PREFIX+'0':
            continue
        state=e.get('spriteState')
        bands=[library.get(PREFIX+str(i),{}) for i in range(len(EDGES)-1)]
        if (e.get('matchKind')!='exact' or e['prototype']!=OWNER or state not in (STATE,STATE+'_off') or
                any(p.get('referencePrototype')!=OWNER or state not in p.get('spriteStates',{}) for p in bands)):
            e.update(baseModelId=PREFIX+'0',modelId=None,modelStatus=None,matchKind='unmapped',
                     unsupportedState='Expected the complete Hybrisa floor unit and original status layer')
            continue
        key=PREFIX+':assembled:'+state
        variants[key]=[p for band in bands for p in band['spriteStates'][state]['frames'][0]['parts']]
        e['geometryKey']=key


def seat(instances,records):
    units=[e for e in instances if e.get('modelId')==PREFIX+'0']
    if not units:
        return
    grates=set()
    for e in instances:
        if (e.get('modelId')!='CMU3DHybrisaElevatorGrate' or e.get('matchKind')!='exact' or
                e['prototype']!='RMCCatwalkHybrisaElevator'):
            continue
        data=records[e['id']]['components']
        if data['Transform'].get('anchored') is False or data.get('Sprite',{}).get('visible') is False:
            continue
        grates.add((data['Transform'].get('parent'),*e['position']))
    for e in units:
        parent=records[e['id']]['components']['Transform'].get('parent')
        x,y,z=e['position']
        if (parent,x,y,z) in grates or (parent,x+1,y,z) in grates:
            dx,dy,dz=e.get('renderOffset',[0,0,0])
            e['renderOffset']=[dx,dy,dz+.045]
