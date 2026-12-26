"""Fit the existing SMES artwork below the lower-deck engine routers."""
import json

import yaml

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from author_ship_hulls import box
from scene import finite_vector


def main():
    ref = 'CMUHunterShipPlacedCMSMESBasicSmesSouth'
    survey = json.loads((GENERATED/'architecture-hunter-power-cabinets.json').read_bytes())
    sprite = survey['families'][ref]['sprite']
    base = bm.WORLD_SOURCE/'colony_architecture_hunter_power_bays.yml'
    cases = [m for _, rows in bm.model_files(base) for m in rows if m['id'].startswith('CMU3DHunterMainPowerCabinet')]
    first, second = cases
    assert first['parts'] == second['parts'] and sprite['sprite'] == first['referenceRsi']
    parts = []
    for part in first['parts']:
        x0, y0, z0 = finite_vector(part['min'], 3)
        x1, y1, z1 = finite_vector(part['max'], 3)
        label = part['label']
        if label == 'rear cover':
            parts.append(box(label, (x0, y0, .065), (x1, y1, .92425), part['color']))
            continue
        floor = label.startswith(('floor bearings', 'outer case'))

        def height(z):
            # Undo the offset cabinet's three-row inlet slope before registering
            # each painted row to the cable-side guard's pixel grid.
            row = round(20*z) if floor or z >= .15 else round(3*(z-.057)/(.15-.057))
            return 0 if row == 0 and floor else .018 + row/32

        # The central skirt bears on the low wires in front of the taller plug.
        # The two full-depth side rails straddle the plug and carry the cabinet.
        front = y0 - .14
        back = y1 if y1 > 0 else y1 - .14
        paint = {k:part[k] for k in ('surface','surfaceAxis') if k in part}
        parts.append(box(label, (x0, front, height(z0)), (x1, back, height(z1)), part['color'], **paint))
    model = dict(first, id='CMU3DHunterLowerPowerCabinet', sourcePrototypes=[ref], referencePrototype=ref,
                 sourceSpriteOffset='0,0', groundOffset='0,0', parts=parts,
                 spriteStates={'smes':dict(delays=[1],frames=[dict(parts=parts)])},
                 description='Lower engine-bay SMES. The standing face uses 1/32 tile per row above the '
                 '0.018 tile cable tracks. Housing depth, skirt recess and rear cover are inferred. '
                 'Both outboard feet reach the deck below the router.')
    (bm.WORLD_SOURCE/'colony_architecture_hunter_lower_power.yml').write_text(
        yaml.safe_dump([model],sort_keys=False,width=110), encoding='utf-8')


if __name__ == '__main__':
    main()
