# CMU14 - keep a register clear of a sliding glass door on the same counter.
import math


def fit_registers(instances):
    """Keep a fixed gap from the track, including while the door is open."""
    tills = [e for e in instances if e.get('modelId') == 'CMU3DMapTillEast'
             and e.get('matchKind') == 'exact' and e.get('support')]
    if not tills:
        return
    by_id = {e['id']: e for e in instances}
    doors = [e for e in instances if e.get('modelId') == 'CMU3DWindoor' and e.get('matchKind') == 'exact']
    for till in tills:
        counter = by_id.get(till['support']['entity'])
        if not counter or counter.get('modelId') != 'CMU3DPrisonTable' or counter.get('matchKind') != 'exact':
            continue
        if math.dist(till['position'], counter['position']) > .001:
            continue
        x, y, z = till.get('renderOffset', [0, 0, 0])
        if abs(x) > .001 or abs(y) > .001:
            continue
        yaw = till.get('renderYaw', till['yaw'])
        for door in doors:
            if math.dist(till['position'], door['position']) > .001:
                continue
            angle = door.get('renderYaw', door['yaw']) - yaw + math.pi / 2
            if abs(math.remainder(angle, math.tau)) > .001:
                continue
            # The rear casting reaches .40625 and the inner track starts at .36.
            till['renderOffset'] = [x + .05 * math.cos(yaw), y + .05 * math.sin(yaw), z]
            break
