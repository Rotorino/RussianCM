"""Bind the large grinder sprite to the stock beaker fill."""
from author_map_shipgrinders import LARGE


def initial(model,defaults,saved,layers):
    owner=model.get('referencePrototype')
    if owner != LARGE or set(saved)-{'Transform'} or 'ReagentGrinder' not in defaults:
        return None,'Grinder needs an unmodified source and known slot state'
    states=('grinder_empty','grinder_beaker_attached')
    visuals=defaults.get('GenericVisualizer',{}).get('visuals',{})
    rules=visuals.get('enum.ReagentGrinderVisualState.BeakerAttached',{}).get('grinder',{})
    if (layers!=[dict(state=model['referenceState'],map=['grinder'])] or
            'beakerSlot' not in defaults.get('ItemSlots',{}).get('slots',{}) or
            {str(k).lower():v for k,v in rules.items()}!={'false':dict(state=states[0]),'true':dict(state=states[1])}):
        return None,'Grinder visualizer or beaker slot differs from the stock source'
    fill=defaults.get('ContainerFill',{}).get('containers',{})
    if fill!={'beakerSlot':['LargeBeaker']}:
        return None,'Unrecognized grinder beaker contents'
    return states[1],None
