"""Build the four source views of the colony communications and records terminals."""
import argparse
from hashlib import sha256

from author_console_variants import RSI, compose, frame
import build_models as bm
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

DESIGNS = {
    'comm_alt': ('Communications', ['RMCPropCommunicationsConsoleAlt']),
    'security': ('SecurityRecords', ['RMCSecurityRecordsConsoleAlt']),
    'terminal': ('Systems', ['RMCSystemsComputer', 'AUDepartmentConsoleHydroponics',
                             'AUDepartmentConsoleLumbermill']),
}
MODEL = bm.WORLD_SOURCE / 'cmu_map_console_fixtures.yml'


class ConsoleArt(FixtureSurfaces):
    def store(self, image, context):
        digest = sha256(bytes(image.size) + image.tobytes()).hexdigest()[:24]
        name = 'Print' + digest
        uid = 'CMU3DMap' + self.batch + name
        if uid in self.entries:
            return uid
        return self.crop(name, image, (0, 0, *image.size))


def models(pool):
    for state, (name, refs) in DESIGNS.items():
        directions = ('South', 'North', 'East', 'West')
        ids = ['CMU3DMapConsole' + name + direction for direction in directions]
        for direction, uid in enumerate(ids):
            first, delays = frame(state, direction, 0)
            assert first.getbbox() == ((7,0,25,23), (7,0,25,21), (3,3,24,24), (8,3,29,24))[direction]
            frames = [dict(parts=compose(state, tick, pool, direction)) for tick in range(len(delays))]
            yield dict(type='cmu3DModel', id=uid, label=name + ' console / ' + directions[direction],
                       status='draft', sourcePrototypes=refs if direction == 0 else [],
                       referencePrototype=refs[0], referenceRsi=RSI, referenceState=state,
                       referenceDirection=direction, sourceDirections=4, directionalModels=ids,
                       sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                       groundOffset='0,0', placement='surface', parts=frames[0]['parts'],
                       spriteStates={state: dict(frames=frames, delays=delays)},
                       description='Four-view cast case, recessed display and sloped keyboard. See SOURCES_MAP_CONSOLE_FIXTURES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = ConsoleArt('ConsoleFixtures', 38301, 38600, check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_console_fixtures.py', entries, check)
