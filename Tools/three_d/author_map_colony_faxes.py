"""Author the colony faxes from their shared display and paper-feed RSI."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

RSI = '_RMC14/Structures/Machines/fax_machine.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_colony_faxes.yml'
PROTOTYPES = ['CMFaxColonyAdmin', 'CMFaxCLF', 'CMFaxWY', 'CMFaxPress', 'CMFaxProvost',
              'CMFaxSPP', 'CMFaxTSE', 'CMFaxHighCom', 'RMCFaxColony']


def colony_fax(pool):
    sources = Sources()
    base = np.asarray(sources.frame(RSI, 'icon'))
    y, x = np.indices(base.shape[:2])
    # Use the established scanner, output tray and control tower elevations.
    sections = [('Scanner cover', .34), ('Rear feed lip', .36), ('Feed recess', .30),
                ('Output tray', .092), ('Control tower', .33), ('Display bezel', .35),
                ('Output slot', .27)]
    casing = np.select([x >= 21, y >= 23, y == 20, (y == 10) & (x >= 6) & (x <= 18), y <= 12],
                       [5, 4, 7, 3, 2], default=1)
    casing[(x >= 23) & (x <= 28) & (y >= 12) & (y <= 17)] = 6
    states = {}
    for definition in sources.metadata[RSI]['states']:
        state = definition['name']
        delays = definition['delays'][0]
        frames = []
        for index in range(len(delays)):
            pixels = np.asarray(sources.frame(RSI, state, frame=index))
            # The moving sheet and mouse pass through the rear slot. Keep the
            # scanner body beneath them and the narrow exposed ends above it.
            feed = (y <= 8) & (pixels != base).any(axis=2) & (pixels[:, :, 3] > 0)
            housing = pixels.copy()
            housing[y <= 8] = base[y <= 8]
            prefix = state.title().replace('_', '') + str(index)
            parts = cable_relief(pool, prefix+'Housing', housing, casing, sections)
            if feed.any():
                paper = np.zeros_like(pixels)
                paper[feed] = pixels[feed]
                mouse = state == 'inserting_mouse'
                height = .401 if mouse else .366
                moving = cable_relief(pool, prefix+'Insert', paper, feed,
                                      [('Inserted mouse' if mouse else 'Feed paper', height)])
                for piece in moving:
                    piece['min'][2] = max(.36, piece['min'][2])
                parts.extend(moving)
            verify_top_projection(pool, parts, pixels, prefix)
            frames.append(dict(parts=parts))
        states[state] = dict(delays=delays, frames=frames)
    return dict(type='cmu3DModel', id='CMU3DMapColonyFax', label='Colony fax machine', status='draft',
                sourcePrototypes=PROTOTYPES, referencePrototype=PROTOTYPES[0], referenceRsi=RSI,
                referenceState='icon', sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=True,
                useEntityRotation=True, placement='surface', spriteStates=states, parts=states['icon']['frames'][0]['parts'],
                description='See SOURCES_MAP_COLONY_FAXES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('ColonyFaxes', 48860, 48999, check, reuse_crops=True)
    model = colony_fax(pool)
    pool.finish()
    export_batch(MODEL, 'author_map_colony_faxes.py', [model], check)
