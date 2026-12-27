# CMU14 - map fixture review.
"""Keep full wood bundles inside the lip of the open storage rack."""


def seat_full_planks(instances):
    racks = {e['id']: e for e in instances if e.get('modelId') == 'CMU3DStorageRack'
             and e.get('matchKind') == 'exact' and abs(e.get('renderYaw', e['yaw'])) < .00001}
    for item in instances:
        if (item.get('prototype') != 'RMCPlankWood50' or item.get('modelId') != 'CMU3DMapPlankSingles'
                or item.get('spriteState') != 'wood_4' or item.get('matchKind') != 'exact'
                or abs(item.get('renderYaw', item['yaw'])) > .00001):
            continue
        rack = racks.get((item.get('support') or {}).get('entity'))
        if not rack:
            continue
        dx, dy, dz = item.get('renderOffset', (0, 0, 0))
        rx, ry, rz = rack.get('renderOffset', (0, 0, 0))
        x = item['position'][0] + dx - rack['position'][0] - rx
        y = item['position'][1] + dy - rack['position'][1] - ry
        # The first board extends six pixels south. The rack's two front
        # uprights start at -.252. Leave .001 clearance on the supported side.
        shift = 6/32 - .251 - y
        if abs(dz-rz-.95) < .00001 and abs(x) < .025 and 0 < shift < 1/32:
            item['renderOffset'] = [dx, round(dy+shift, 6), dz]
