# CMU14
"""Closed save and live-layer assembly for AU14 alley dumpsters."""
from author_map_alleybins import ART,COLORS,PREFIX


def initial(model,defaults,saved):
    color=model['referenceState']
    expected=dict(type='Sprite',sprite=ART,noRot=True,drawdepth='Overdoors',offset='0.5,0.5',state=color,
                  layers=[dict(state=color),dict(state=color+'-open',map=['openLayer'])])
    visibility=defaults.get('GenericVisualizer',{}).get('visuals',{}).get('enum.SharedBagOpenVisuals.BagState',{})
    if (color not in COLORS or 'Storage' not in defaults or set(saved)-{'Transform'} or
            defaults.get('Sprite')!=expected or
            visibility.get('openLayer')!={'Open':{'visible':True},'Closed':{'visible':False}}):
        return None,'Unknown dumpster appearance or storage override'
    return color,None


def frame_parts(lib,uid,state,frame):
    return [p for i in range(6) for p in lib[uid[:-1]+str(i)]['spriteStates'][state]['frames'][frame]['parts']]


def assemble(instances,library,variants):
    for e in instances:
        uid=e.get('modelId') or ''
        if not uid.startswith(PREFIX):
            continue
        state=e.get('spriteState')
        bands=[library.get(uid[:-1]+str(i),{}) for i in range(6)]
        if (e.get('matchKind')!='exact' or state not in COLORS or e['prototype']!='AU14Dumpster'+state.title() or
                any(b.get('referencePrototype')!=e['prototype'] or b.get('referenceRsi')!=ART or
                    b.get('referenceDirection')!=e.get('sourceDirection') or
                    state not in b.get('spriteStates',{}) for b in bands)):
            e.update(baseModelId=uid,modelId=None,modelStatus=None,matchKind='unmapped',
                     unsupportedState='Incomplete dumpster or unverified storage layers')
            continue
        key=uid+':closed'
        variants[key]=frame_parts(library,uid,state,0)
        e['geometryKey']=key
