"""Author both dropped poses of the dark Weyland-Yutani baseball cap."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection
from planet_placed_glb_check import placed_meshes


MODEL = bm.WORLD_SOURCE / 'cmu_map_corporate_cap.yml'
PROTOTYPE = 'RMCHeadCapWestonYamadaDark'
RSI = '_RMC14/Objects/Clothing/Head/PMC/hybrisa_cap.rsi'


def models(pool):
    source = Sources()
    y, x = np.indices((32, 32))
    radius = ((x - 17) / 7.1) ** 2 + ((y - 16) / 4.9) ** 2
    field = np.select([radius < .22, radius < .55, radius < .87, y <= 19],
                      [5, 4, 3, 2], default=1)
    sections = [('Bill', .034), ('Lower crown', .079), ('Side panels', .126),
                ('Upper panels', .166), ('Crown', .19)]
    base = 'CMU3DMapDarkCorporateCap'
    for state, heights in [('icon', field), ('icon_flipped', np.fliplr(field))]:
        pixels = np.asarray(source.frame(RSI, state))
        name = 'Forward' if state == 'icon' else 'Flipped'
        parts = cable_relief(pool, name, pixels, heights, sections)
        # Join each higher panel to the tier below it, leaving the crown hollow.
        underside = {'Bill': 0, 'Lower crown': 0, 'Side panels': .068,
                     'Upper panels': .115, 'Crown': .155}
        for part in parts:
            if 'surface' not in part:
                part['min'][2] = underside[part['label']]
        verify_top_projection(pool, parts, pixels, state)
        folded = state == 'icon_flipped'
        yield dict(type='cmu3DModel', id=base + ('Flipped' if folded else ''),
                label='Dark Weyland-Yutani cap, ' + name.lower(), status='draft',
                sourcePrototypes=[] if folded else [PROTOTYPE], folded=folded,
                alternateFoldModel=base if folded else base + 'Flipped',
                referencePrototype=PROTOTYPE, referenceRsi=RSI, referenceState=state,
                sourceDirections=1,
                useEntityRotation=True, placement='surface',
                parts=parts,
                description='Dropped bill and crown. See SOURCES_MAP_CORPORATE_CAP.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('CorporateCap', 52536, 53247, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_corporate_cap.py', entries, check)
    y, x = np.indices((32, 32))
    probes = np.column_stack(((x.ravel()-15.5)/32, (y.ravel()-15.5)/32))
    for entry in entries:
        roots, trace = placed_meshes(FIXTURE_OUTPUT / (entry['id'] + '.glb'), standalone=True)
        actual = trace(roots[None], probes, highest=True)[1].reshape(32, 32, 4)
        stock = np.asarray(Sources().frame(RSI, entry['referenceState']))
        opaque = stock[:,:,3] > 0
        assert np.array_equal(actual[:,:,3], stock[:,:,3])
        assert np.array_equal(actual[opaque], stock[opaque])
