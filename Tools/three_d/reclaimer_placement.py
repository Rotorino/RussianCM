"""Support the inherited CMU intake on its co-located conveyor."""
from math import cos


def seat_intake(instances, records):
    intakes = [v for v in instances if v.get('prototype') == 'CMURecycler' and v.get('matchKind') == 'exact'
               and v.get('modelId') in ('CMU3DShipRecyclerEast', 'CMU3DShipRecyclerWest')]
    if not intakes:
        return

    def pivot(v):
        return records[v['id']]['components']['Transform'].get('parent'), *v['position']

    belts = {pivot(v) for v in instances if v.get('prototype') == 'ConveyorBelt' and
             v.get('matchKind') == 'exact' and v.get('modelId') == 'CMU3DConveyorBelt' and
             abs(cos(v['yaw'])) < .00001 and
             records[v['id']]['components'].get('Sprite', {}).get('visible') is not False}
    for item in intakes:
        if pivot(item) in belts:
            # The end markers are 0.016 above the rails under the outer feet.
            dx, dy, z = item.get('renderOffset', [0, 0, 0])
            item['renderOffset'] = [dx, dy, z + .176]
