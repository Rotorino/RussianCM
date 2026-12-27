"""Build the portable CMU gas canisters from their single stock sprite layer."""
import argparse
import math

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import ATMOS, assembly
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_gas_canisters.yml'
INSERTED_INDICATOR = 'CMU3DMapTankPressureIndicator'
REFS = {
    'grey': ['CMUCanisterAir', 'CMUCanisterEmpty'],
    'redws': ['CMUCanisterNitrousOxide'],
    'red': ['CMUCanisterNitrogen'],
    'yellow': ['CMUCanisterPhoron'],
    'orange': ['CMUCanisterPlasma'],
    'black': ['CMUCanisterCarbonDioxide'],
}


def pressure_lamps(pool, source, state, basis, body):
    poses = {state: dict(frames=[dict(parts=body)], delays=[1])}
    for level in range(4):
        name = f'can-o{level}'
        meta = next(s for s in source.metadata[ATMOS]['states'] if s['name'] == name)
        delays = meta.get('delays', [[1]])[0]
        frames = []
        for i in range(len(delays)):
            overlay = source.frame(ATMOS, name, frame=i)
            finish = Image.alpha_composite(basis, overlay)
            # The indicator is painted onto the shell. Preserve its translucent
            # edges against this particular finish, with no doubled back face.
            finish.putalpha(overlay.getchannel('A').point(lambda alpha: 255 if alpha else 0))
            lamps = []
            for left in range(7, 25, 2):
                band = finish.crop((left, 0, left + 2, 32))
                if not (bounds := band.getbbox()):
                    continue
                x0, top, x1, bottom = bounds
                rect = (left + x0, top, left + x1, bottom)
                ink = pool.crop(f'{state}Lamp{level}Frame{i}Band{left}', finish, rect)
                front = -math.sqrt(9**2 - (left + 1 - 16)**2) / 32 - .008
                lamps.append(part('Pressure indicator', [(rect[0]-16)/32, front, (32-bottom)/26],
                                  [(rect[2]-16)/32, front+.007, (32-top)/26], '#FFFFFF',
                                  surface=ink, surfaceAxis='XZ', unshaded=True))
            frames.append(dict(parts=body + lamps))
        poses[name] = dict(frames=frames, delays=delays)
    return poses


def accessory(pool, source, name):
    image = source.frame(ATMOS, name)
    parts = []
    for left in range(5, 29, 2):
        band = image.crop((left, 0, left + 2, 32))
        if not (bounds := band.getbbox()):
            continue
        x0, top, x1, bottom = bounds
        rect = (left + x0, top, left + x1, bottom)
        # Follow the shell to its edge, then carry the projecting coupling
        # at the same depth as its connection to the outermost stave.
        distance = min(abs(left + 1 - 16), 8)
        front = -math.sqrt(9**2 - distance**2) / 32 - .004
        ink = pool.crop(f'{name[4:]}Band{left}', image, rect)
        parts.append(part(name, [(rect[0]-16)/32, front, (32-bottom)/26],
                          [(rect[2]-16)/32, front+.003, (32-top)/26], '#FFFFFF',
                          surface=ink, surfaceAxis='XZ'))
    return parts


def tank_light(pool, source):
    # Two pixels of the pressure light overlap the inserted-tank door. During
    # the empty pulse their translucent colors depend on the actual underlay.
    state = 'can-o0'
    tank = source.frame(ATMOS, 'can-open')
    delays = next(s for s in source.metadata[ATMOS]['states'] if s['name'] == state)['delays'][0]
    frames = []
    for i in range(len(delays)):
        image = source.frame(ATMOS, state, frame=i)
        mask = np.asarray(tank)[:, :, 3].astype(bool) & np.asarray(image)[:, :, 3].astype(bool)
        finish = Image.alpha_composite(tank, image)
        finish.putalpha(Image.fromarray(mask.astype('uint8') * 255))
        rect = finish.getbbox()
        assert rect == (11, 20, 12, 22)
        ink = pool.crop(f'InsertedTankLamp{i}', finish, rect)
        front = -math.sqrt(9**2 - 4**2) / 32 - .012
        patch = part('Pressure indicator over installed tank',
                     [-5/32, front, 10/26], [-4/32, front+.004, 12/26],
                     '#FFFFFF', surface=ink, surfaceAxis='XZ', unshaded=True)
        frames.append(dict(parts=[patch]))
    return dict(type='cmu3DModel', id=INSERTED_INDICATOR,
                label='Pressure pulse over inserted tank', status='draft', sourcePrototypes=[],
                referencePrototype='CMUCanisterEmpty', referenceRsi=ATMOS, referenceState=state,
                sourceDirections=1, sourceSpriteOffset='0,0', parts=frames[0]['parts'],
                spriteStates={state: dict(frames=frames, delays=delays)})


def canisters(pool):
    source = Sources()
    accessories = {name: accessory(pool, source, name) for name in ('can-connector', 'can-open')}
    row, column = np.indices((32, 32))
    for state, prototypes in REFS.items():
        image = source.frame(ATMOS, state)
        profiles = []
        # Each two-pixel stave follows the chord of the round pressure vessel.
        # Split the guard and spindle so the protective ring has a real opening.
        spindle = (column >= 14) & (column < 19) & (row >= 4) & (row < 8)
        profiles.append(('Valve spindle', spindle, -.045, .045))
        for left in range(7, 25, 2):
            band = (column >= left) & (column < left + 2)
            depth = math.sqrt(9**2 - (left + 1 - 16)**2) / 32
            profiles.append((f'Valve guard {left}', band & (row < 10), -depth, depth))
            profiles.append((f'Tank wall {left}', band, -depth, depth))
        parts = assembly(pool, image, state, state, 0, profiles=profiles, pixels_per_tile=26)
        poses = pressure_lamps(pool, source, state, image, parts)
        for name, attachment in accessories.items():
            poses[name] = dict(frames=[dict(parts=parts + attachment)], delays=[1])
        yield dict(type='cmu3DModel', id='CMU3DMapGasCanister'+state.title(),
                   label=state+' gas canister', status='draft', sourcePrototypes=prototypes,
                   referencePrototype=prototypes[0], referenceRsi=ATMOS, referenceState=state,
                   sourceDirections=1, sourceSpriteOffset='0,0', parts=parts,
                   spriteStates=poses, insertedTankIndicator=INSERTED_INDICATOR,
                   description='Portable gas canister. See SOURCES_MAP_GAS_CANISTERS.md.')
    yield tank_light(pool, source)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('GasCanisters', 44400, 45299, check)
    entries = list(canisters(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_gas_canisters.py', entries, check)
