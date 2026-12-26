"""Author the three remaining printed wall calendar designs."""
import argparse

import build_models as bm
from author_map_poster_fixtures import printed_parts
from author_redux_coverage import Sources
from inventory import load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_calendars.yml'
SOURCE = bm.ROOT / 'Resources/Prototypes/_RMC14/Entities/Structures/Wallmounts/calendar.yml'
BACKINGS = {
    'RMCCalendarSPP': ['RMCWallStrataHull', 'RMCWallStrataReinforced'],
    'RMCCalendarUNMC': ['CMWallMetal', 'CMWallReinforced'],
    'RMCCalendarWeYa': ['CMWallMetalAlmayer', 'CMWallReinforced', 'CMWallReinforcedHeavyAlmayer',
                        'CMWallSolaris', 'CMWallSolarisReinforced', 'RMCWallChigusa', 'RMCWallHybrisaReinforced'],
}


def calendars(pool):
    source = Sources()
    defs = {row['id']: row for row in load_yaml(SOURCE.read_bytes())}
    def sprite(proto):
        return next(c for c in defs[proto]['components'] if c['type'] == 'Sprite')
    rsi = sprite('RMCCalendarBase')['sprite']
    for prototype, backings in BACKINGS.items():
        state = sprite(prototype)['state']
        image = source.frame(rsi, state)
        yield dict(type='cmu3DModel', id='CMU3DMap'+prototype, label=defs[prototype]['suffix']+' wall calendar',
                   status='draft', sourcePrototypes=[prototype], referencePrototype=prototype, referenceRsi=rsi,
                   referenceState=state, sourceDirections=1, wallMounted=True, fitInsideWall=True,
                   useEntityRotation=True, wallPaper=True, backWallMountTargets=backings,
                   parts=printed_parts(pool, prototype, image, 1.1125),
                   description='Original calendar print and cut backing. See SOURCES_MAP_CALENDARS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('Calendars', 49100, 49119, check)
    entries = list(calendars(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_calendars.py', entries, check)
