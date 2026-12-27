"""Place cabin seat feet on the visible deck plate or life-support grating."""
from collections import defaultdict

from placement import vector
from prefab_fitting_placement import overlap, rectangles


def apply(instances, library, variants, records):
    seats = [e for e in instances if (e.get('modelId') or '').startswith('CMU3DMohawkCabinSeat') and e['matchKind']=='exact']
    if not seats:
        return
    supports = defaultdict(list)
    for e in instances:
        m = library.get(e.get('modelId'),{})
        if (e['matchKind']=='exact' and (m.get('id')=='CMU3DMapLifeSupportVent' or
            (m.get('id','').startswith('CMU3DShellCMUMohawk') and m.get('referenceState') in ('panel_half','platform_decal')))):
            parent = records[e['id']]['components']['Transform']['parent']
            supports[parent].extend(rectangles(e,library,variants,False))
    for e in seats:
        parent = records[e['id']]['components']['Transform']['parent']
        m = library[e['modelId']]
        parts = variants.get(e.get('geometryKey'),m['parts'])
        feet = [(r,vector(p['min'])[2]) for p,r in zip(parts,rectangles(e,library,variants,False))
                if p['label']=='Floor mounting']
        base = e.get('elevation',0)
        top = max((s[-1]-bottom for s in supports[parent] for f,bottom in feet if overlap(f,s)),default=base)
        if top>base:
            offset = list(e.get('renderOffset',(0,0,0)))
            offset[2] += top-base
            e['renderOffset'] = offset
            e['mohawkSeatDeckHeight'] = top-base
