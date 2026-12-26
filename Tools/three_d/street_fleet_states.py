# CMU14
"""Select the complete directional civilian fleet profile and frame."""
from author_map_streetfleet import ART, PREFIX, STATES

COUNTS={'BlueVan':7,'MaintenanceVan':9,'PizzaVan':9,'WhiteVan':9}


def frame_parts(lib,uid,name,frame):
    state=STATES[name]
    return [p for i in range(COUNTS[name])
            for p in lib[uid[:-2]+f'{i:02}']['spriteStates'][state]['frames'][frame]['parts']]


def assemble(instances,library,variants):
    for e in instances:
        uid=e.get('modelId') or ''
        if not uid.startswith(PREFIX):
            continue
        name=e['prototype'].removeprefix('AU14PropVehicle')
        state=e.get('spriteState')
        bands=[library.get(uid[:-2]+f'{i:02}',{}) for i in range(COUNTS.get(name,0))]
        if (not bands or not uid.endswith('00') or e.get('matchKind')!='exact' or state!=STATES[name] or
                any(p.get('referencePrototype')!=e['prototype'] or p.get('referenceRsi')!=ART or
                    p.get('referenceDirection')!=e.get('sourceDirection') or
                    state not in p.get('spriteStates',{}) for p in bands)):
            e.update(baseModelId=uid,modelId=None,modelStatus=None,matchKind='unmapped',
                     unsupportedState='Incomplete vehicle or changed directional artwork')
            continue
        key=uid+':assembled:'+state
        variants[key]=frame_parts(library,uid,name,0)
        e['geometryKey']=key
