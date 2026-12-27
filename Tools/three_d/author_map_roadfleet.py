"""Mapped side-profile trucks, box vans and ambulance from 128 x 64 vehicle sheets."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from map_fixture_surfaces import FixtureSurfaces


MODEL = bm.WORLD_SOURCE / 'cmu_map_roadfleet.yml'
FLEET = 'CMU14/Structures/vehicles/largevehicles.rsi'
COLONY = '_RMC14/Structures/Vehicles/vehicles3.rsi'
DIRECTIONS = ('South', 'North', 'East', 'West')
VEHICLES = {
    'AU14LargeTruckArmoredBlue': 'armored_truck_blue',
    'AU14LargeTruckArmoredTeal': 'armored_truck_teal',
    'AU14LargeTruckArmoredWYBlack': 'armored_truck_wy_black',
    'AU14LargeTruckArmoredWYWhite': 'armored_truck_wy_white',
    'AU14LargeTruckLongBrown': 'longtruck_brown',
    'AU14LargeTruckLongKellandMining': 'longtruck_kelland_damage_3',
    'AU14LargeTruckLongWYBlack': 'longtruck_wy_black_damage_3',
    'AU14LargeTruckLongWYBlue': 'longtruck_wy_blue_damage_2',
    'AU14PropVehicleAmbulance': 'ambulance',
    'RMCPropVehicleBoxVanMaintWhite': 'box_van_maintenancewhite',
    'RMCPropVehicleBoxVanRedF': 'box_van_red_f',
    'RMCPropVehicleLoaderTruckBlue': 'armored_truck_blue',
    'RMCPropVehicleLoaderTruckBlueFilledF': 'armored_truck_blue_loaded_f',
    'RMCPropVehicleLoaderTruckTealF': 'armored_truck_teal_f',
    'RMCPropVehicleLoaderTruckWhite': 'armored_truck_white',
    'RMCPropVehicleLoaderTruckWhiteFilledF': 'armored_truck_white_loaded_f',
    'RMCPropVehicleLongTruckBlue': 'longtruck_blue',
    'RMCPropVehicleLongTruckBlueF': 'longtruck_blue_f',
    'RMCPropVehicleLongTruckWeYaBlueF': 'longtruck_wy_blue_f',
    'RMCPropVehicleSmallTruckBlueF': 'small_truck_blue_f',
    'RMCPropVehicleSmallTruckBrown': 'small_truck_brown',
    'RMCPropVehicleSmallTruckGreen': 'small_truck_green',
    'RMCPropVehicleSmallTruckMiningF': 'small_truck_mining_f',
}


def sections(state, direction, image):
    y,x = np.indices((64,128))
    left,top,right,bottom = image.getbbox()
    flipped = direction in (1,3) or state.endswith('_f')
    x = right-1-x if flipped else x-left
    van = state.startswith(('box_van','ambulance'))
    cab_end = 32 if state.startswith(('armored','ambulance')) else 20
    # The compact truck's lower bumper returns inside the front wheel face.
    bumper = (state.startswith('small_truck')) & (x < 2) & (y >= bottom-7)
    return [
        ('Bumper return', bumper, .285, 0),
        ('Tires', y >= bottom-7, .51, .27),
        ('Wheel arch', y >= bottom-13, .525, 0),
        ('Chassis', y >= bottom-17, .443, 0),
        ('Cab glass', (x < cab_end-3) & (y < top+18), .404, 0),
        ('Cab', x < cab_end, .485, 0),
        ('Roof seam', y < top+3, .495, 0),
        ('Side panel' if van else 'Cargo body', y < bottom-21, .471 if van else .459, 0),
        ('Sill', y >= bottom-21, .488, 0),
    ]


def assembly(pool, image, key, state, direction, shift):
    pixels = np.asarray(image)
    remaining = pixels[:, :, 3] > 0
    assert image.size == (128, 64) and np.all(pixels[remaining, 3] == 255)
    bottom = image.getbbox()[3]
    parts = []

    def block(label, rect, near, far, color, **extra):
        left, top, right, base = rect
        lo = [shift + (left - 64) / 32, near, (bottom - base) / 32]
        hi = [shift + (right - 64) / 32, far, (bottom - top) / 32]
        parts.append(part(label, lo, hi, color, **extra))

    for label, mask, depth, gap in sections(state, direction, image):
        used = remaining & mask
        if not used.any():
            continue
        remaining &= ~used
        region = np.zeros_like(pixels)
        region[used] = pixels[used]
        face = Image.fromarray(region)
        color = '#%02X%02X%02X' % tuple(np.median(pixels[used, :3], axis=0).astype(int))
        # Keep the inferred side relief inside a single-tile lane. The painted
        # side profile still occupies the complete 128-pixel source width.
        # Keep the long truck and armored transport inside the clear lane beside
        # the stool and reinforced corner. The van's upper box steps inward
        # over the wheel arches, leaving space for the wall-mounted APC.
        scale = .74 if state.startswith(('longtruck', 'armored')) else .91
        depth *= scale
        if state.startswith('box_van') and label in ('Side panel', 'Roof seam'):
            depth = .30
        gap *= scale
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
    src = Sources()
    for owner,state in VEHICLES.items():
        cardinal = owner.startswith('AU14')
        rsi = FLEET if cardinal else COLONY
        x = .5 if cardinal else 1.5
        ids = ['CMU3DMapRoad'+owner+face for face in (DIRECTIONS if cardinal else ('',))]
        src.frame(rsi,state)
        entry = next(e for e in src.metadata[rsi]['states'] if e['name']==state)
        assert entry.get('directions',1)==len(ids)
        for index,uid in enumerate(ids):
            timing = entry.get('delays',[[1]]*len(ids))[index]
            frames = [dict(parts=assembly(pool,src.frame(rsi,state,index,i),uid+'Frame'+str(i),state,index,x))
                      for i in range(len(timing))]
            rotation = (dict(directionalModels=ids,referenceDirection=index,yawOffset=RSI_YAW_OFFSET[index])
                        if cardinal else dict(sourceSpriteRotates=True,useEntityRotation=True))
            yield dict(type='cmu3DModel',id=uid,status='draft',label=state+' '+DIRECTIONS[index],
                       sourcePrototypes=[owner] if index==0 else [],referencePrototype=owner,
                       referenceRsi=rsi,referenceState=state,sourceDirections=len(ids),sourceSpriteOffset=f'{x},0.5',
                       parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=timing)},**rotation,
                       description='See SOURCES_MAP_ROADFLEET.md for vehicle projections and offsets.')


def author(check):
    pool = FixtureSurfaces('RoadFleet', 36864, 53247, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_roadfleet.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
