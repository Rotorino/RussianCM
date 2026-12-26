"""Directional cargo vehicle props from the 64-pixel colony vehicle sheet."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from map_fixture_surfaces import FixtureSurfaces


MODEL = bm.WORLD_SOURCE / 'cmu_map_colony_vehicles.yml'
RSI = '_RMC14/Structures/Vehicles/vehicles2.rsi'
DIRECTIONS = ('South', 'North', 'East', 'West')
VEHICLES = {
    'RMCPropVehicleCargoCraneDestroyed': 'crane_damaged',
    'RMCPropVehicleCargoCraneSnow': 'crane_snow',
    'RMCPropVehicleCrawler': 'crawler',
    'RMCPropVehicleCrawlerCovered': 'crawler_covered_bed',
    'RMCPropVehicleCrawlerCrate': 'crawler_crate',
    'RMCPropVehicleCrawlerCrate2': 'crawler_crate_alt',
    'RMCPropVehicleCrawlerCrate3': 'crawler_crate_alt2',
    'RMCPropVehicleCrawlerCrateWY': 'crawler_crate_wy',
    'RMCPropVehicleCrawlerFuel': 'crawler_fuel',
    'RMCPropVehicleTractor': 'tractor',
    'RMCPropVehicleTractorDamaged': 'tractor_damaged',
    'RMCPropVehicleTruck': 'truck',
    'RMCPropVehicleTruckBroken': 'truck_damaged',
    'RMCPropVehicleTruckCargo': 'truck_cargo',
    'RMCPropVehicleTruckCargoSnow': 'truck_cargo',
    'RMCPropVehicleTruckMining': 'truck_mining',
    'RMCPropVehicleTruckSnow': 'truck_snow',
    'RMCPropVehicleVan': 'van',
    'RMCPropVehicleVanDamaged': 'van_damaged',
}


def sections(state, direction):
    """Use coordinates in the south-facing artwork for the two handed profiles."""
    y, x = np.indices((64, 64))
    if direction == 1 or direction == (3 if state.startswith('crawler') else 2):
        x = 63 - x
    if state.startswith('crawler'):
        return [
            ('Track', y >= 51, .515, .237),
            ('Track guard', (y >= 44) & (y < 48), .535, 0),
            ('Bed frame', y >= 40, .394, 0),
            ('Windshield', (x < 12) & (y < 30), .341, 0),
            ('Cab window', (x >= 12) & (x < 25) & (y < 29), .405, 0),
            ('Cab', x < 26, .449, 0),
            ('Load', y < 29, .384 if state == 'crawler_fuel' else .425, 0),
            ('Cargo bed', y >= 29, .472, 0),
        ]
    if state.startswith('crane'):
        return [
            ('Running gear', y >= (46 if state == 'crane_snow' else 49), .532, .21),
            ('Sill', y >= 41, .51, 0),
            ('Crane rail', y <= 10, .412, 0),
            ('Cab glass', (x < 24) & (y <= 26), .397, 0),
            ('Cab', x < 25, .49, 0),
            ('Crane post', (x >= 28) & (x <= 36), .467, 0),
            ('Machinery', y >= 24, .448, 0),
            ('Lift', y < 24, .34, 0),
        ]
    if state.startswith('tractor'):
        return [
            ('Tires', y >= 46, .519, .23),
            ('Bumper', y >= 41, .493, 0),
            ('Rear body', y >= 32, .448, 0),
            ('Cab', x <= 25, .473, 0),
            ('Roof', y <= 9, .42, 0),
            ('Load', y < 26, .347, 0),
            ('Rail', y >= 26, .453, 0),
        ]
    van = state.startswith('van')
    return [
        ('Tires', y >= 46, .502, .242),
        ('Bumper', (y >= 40) & ((x < 5) | (x > 58)), .536, 0),
        ('Chassis', y >= 40, .387, 0),
        ('Mirrors', (x <= 4) & (y >= 29), .537, 0),
        ('Windshield', (x < 12) & (y <= 29), .371, 0),
        ('Window', (x < (24 if van else 18)) & (y < 28), .409, 0),
        ('Cab', x < (24 if van else 20), .467, 0),
        ('Rail', y >= 36, .494, 0),
        ('Cargo', y < 36, .458 if van else .423, 0),
    ]


def assembly(pool, image, key, state, direction):
    pixels = np.asarray(image)
    remaining = pixels[:, :, 3] > 0
    assert image.size == (64, 64) and np.all(pixels[remaining, 3] == 255)
    bottom = image.getbbox()[3]
    parts = []

    def block(label, rect, near, far, color, **extra):
        left, top, right, base = rect
        lo = [(left - 32) / 32, near, (bottom - base) / 32]
        hi = [(right - 32) / 32, far, (bottom - top) / 32]
        parts.append(part(label, lo, hi, color, **extra))

    for label, mask, depth, gap in sections(state, direction):
        used = remaining & mask
        if not used.any():
            continue
        remaining &= ~used
        region = np.zeros_like(pixels)
        region[used] = pixels[used]
        face = Image.fromarray(region)
        color = '#%02X%02X%02X' % tuple(np.median(pixels[used, :3], axis=0).astype(int))
        # Keep the inferred side relief inside a single-tile lane. The painted
        # side profile still occupies the complete 64-pixel source width.
        depth *= .91
        gap *= .91
        # Running gear leaves the span between the near and far wheels open.
        for rect in alpha_rectangles(face):
            if gap:
                block(label + ' near', rect, -depth, -gap, color)
                block(label + ' far', rect, gap, depth, color)
            else:
                block(label, rect, -depth, depth, color)
        rect = face.getbbox()
        ink = pool.crop(key + label.replace(' ', ''), face, rect)
        block(label + ' paint', rect, -depth - .001, -depth, '#FFFFFF', surface=ink, surfaceAxis='XZ')
        block(label + ' reverse', rect, depth, depth + .001, '#FFFFFF', surface=ink, surfaceAxis='XZ')
    assert not remaining.any() and len(parts) <= 128, (key, len(parts))
    return parts


def models(pool):
    source = Sources()
    for proto, state in VEHICLES.items():
        prefix = 'CMU3DMapVehicle' + proto.removeprefix('RMCPropVehicle')
        ids = [prefix + facing for facing in DIRECTIONS]
        for direction, uid in enumerate(ids):
            image = source.frame(RSI, state, direction)
            parts = assembly(pool, image, uid, state, direction)
            yield dict(type='cmu3DModel', id=uid, status='draft', label=state + ' ' + DIRECTIONS[direction],
                       referencePrototype=proto, sourcePrototypes=[proto] if direction == 0 else [],
                       referenceRsi=RSI, referenceState=state, sourceDirections=4, referenceDirection=direction,
                       sourceSpriteOffset='0,0', directionalModels=ids, yawOffset=RSI_YAW_OFFSET[direction],
                       parts=parts, spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                       description='See SOURCES_MAP_COLONY_VEHICLES.md.')


def author(check):
    pool = FixtureSurfaces('ColonyVehicles', 49500, 50499, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_colony_vehicles.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
