"""Select a reviewed merged loadout case from its saved rack row and grate positions."""
from collections import defaultdict
from functools import cmp_to_key
from itertools import groupby
from math import isclose


PREFIX = 'CMU3DHunterLoadoutBank'
SOURCE = 'CMU14/HunterShip/obj/items/hunter/pred_vendor.rsi'
GRATE = 'CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterGrateAlphaSouth'
LAYOUTS = {(False, False): '2', (False, True, True, False): '4Grate', (False,) * 5: '5'}


def loadout_poses(records, prototypes, library, transforms, hidden):
    poses = {}
    if not any(PREFIX + suffix in library for suffix in LAYOUTS.values()):
        return poses
    sources = {ref for ref, proto in prototypes.items() if 'YautjaGearRack' in proto.get('components', ())}
    racks = defaultdict(list)
    grates = set()
    for uid, record in records.items():
        ref = record['prototype']
        if ref != GRATE and ref not in sources:
            continue
        if uid in hidden or 'Sprite' in record.get('missingComponents', ()):
            continue
        try:
            x, y, yaw, root = transforms.resolve(uid)
        except ValueError:
            continue
        parent = transforms.local(uid).get('parent')
        if ref == GRATE:
            if record['components'].get('Sprite', {}).get('visible') is not False:
                grates.add((parent, x, y))
            continue
        if 'YautjaGearRack' in record.get('missingComponents', ()):
            continue
        racks[root].append((x, y, uid, parent, yaw))

    # Stock compares Y only when the difference exceeds its row tolerance.
    def compare(a, b):
        coord = 1 if abs(a[1] - b[1]) > .75 else 0
        return (a[coord] > b[coord]) - (a[coord] < b[coord])

    for entries in racks.values():
        row = segment = 0
        entries.sort(key=cmp_to_key(compare))
        groups = []
        for index, entry in enumerate(entries):
            if abs(entry[1] - entries[row][1]) > .75:
                row = segment = index
            elif index and abs(entry[0] - entries[index-1][0] - 1) > .25:
                segment = index
            groups.append((segment, entry))
        for _, members in groupby(groups, key=lambda pair: pair[0]):
            sections = [entry for _, entry in members]
            left, bottom, owner, grid, _ = sections[0]
            mask = tuple((parent, x, y) in grates for x, y, _, parent, _ in sections)
            model = PREFIX + LAYOUTS[mask] if mask in LAYOUTS else None
            if model not in library:
                continue
            for i, (x, y, uid, parent, yaw) in enumerate(sections):
                ref = records[uid]['prototype']
                sprite = prototypes[ref].get('sprite') or {}
                if (parent != grid or not isclose(x - left, i, abs_tol=1e-6) or
                        not isclose(y, bottom, abs_tol=1e-6) or abs(yaw) > 1e-6 or
                        sprite.get('sprite') != SOURCE or records[uid]['components'].get('Sprite')):
                    break
            else:
                poses[owner] = (model, [(x, y) for x, y, *_ in sections])
                for _, _, uid, _, _ in sections[1:]:
                    poses[uid] = None
    return poses
