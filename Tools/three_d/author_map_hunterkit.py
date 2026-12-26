"""Pinned Hunter Ship equipment, clothing and treatment packs."""
import argparse

import numpy as np

import build_models as bm
from author_map_hunter_galley import PROTOTYPES
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_hunterkit.yml'
RSI = 'CMU14/HunterShip/obj/items/hunter/pred_gear.rsi'
PREFIX = 'CMU3DMapHunterKit'
OWNER = 'CMUHunterShipPlacedCMUYautja'
FAMILIES = ('AutoInjectorCrystal', 'AdvancedBruisePackBruteHerbs', 'AdvancedOintmentBurnHerbs', 'AlienHealthAnalyzerScanner',
            'FalconDroneDestroyedFalconDroneDestroyed', 'FalconDroneDisabledFalconDroneEmped',
            'FalconDroneFalconDrone', 'MedicompMedicomp',
            'ScrewdriverScrewdriver', 'ThrallChainshirtMeshShirt',
            'WirecuttersWirescutter')
OWNERS = tuple(OWNER + name + 'South' for name in FAMILIES)


def sections(state, pixels):
    y, x = np.indices((32, 32))
    if state in ('brute_herbs', 'burn_herbs'):
        return np.select([y == 16, y <= 13, y <= 18, y == 23], [1, 2, 3, 4], 5), [
            ('Tie', .07), ('Rolled end', .085), ('Bundle', .106), ('Fold', .04), ('Wrapping', .087)]
    if state in ('crystal', 'thwei_1'):
        return np.select([x < 13, x > 20, y < 16, y >= 20], [1, 2, 3, 4], 5), [
            ('Point', .029), ('End', .045), ('Upper facet', .063), ('Lower facet', .052), ('Crystal', .098)]
    if state == 'scanner':
        return np.select([x >= 20, y >= 19, (x >= 12) & (x <= 18) & (y >= 13) & (y <= 17)],
                         [1, 2, 3], 4), [('Switch', .056), ('Keys', .082), ('Screen', .072), ('Rim', .09)]
    if state == 'medicomp':
        diagonal = y + x // 5
        return np.select([diagonal < 11, diagonal == 11, x < 9, y >= 20, x % 5 == 1],
                         [1, 2, 3, 4, 5], 6), [('Caps', .212), ('Seal', .165), ('Hinge', .12),
                                                ('Bottom rail', .109), ('Slots', .138), ('Case', .158)]
    if state == 'polishing_rag':
        return np.select([x > 19, y >= 19, y >= 17], [1, 2, 3], 4), [
            ('Folded edge', .038), ('Hem', .053), ('Trim', .046), ('Cloth', .063)]
    if state == 'mesh_shirt':
        return np.select([pixels[:, :, 3] < 128, x < 11, x > 19, y >= 17, (x+y) % 2 == 0],
                         [1, 2, 2, 3, 4], 5), [('Mesh gap', .008), ('Sleeve', .031), ('Waist', .046),
                                                ('Link', .071), ('Backing', .059)]
    if state == 'utilitybelt_pred':
        return np.select([y < 17, (x >= 11) & (x <= 20), y < 21, y < 24, y > 26],
                         [1, 2, 3, 4, 5], 6), [('Loops', .048), ('Clasp', .093), ('Belt', .071),
                                                ('Flaps', .124), ('Pouch ends', .083), ('Pouches', .114)]
    if state == 'falcon_drone':
        return np.select([y < 9, y >= 22, (x <= 12) | (x >= 19), y < 16], [1, 2, 3, 4], 5), [
            ('Sensor', .116), ('Tail', .08), ('Wing', .067), ('Shell', .217), ('Drive', .17)]
    if state in ('falcon_drone_destroyed', 'falcon_drone_emped'):
        return np.select([y < 13, y >= 19, x < 13, x >= 19], [1, 2, 3, 4], 5), [
            ('Port wing', .061), ('Starboard wing', .074), ('Tail', .045), ('Sensor', .091), ('Hull', .111)]
    if state == 'wirescutter':
        return np.select([x < 12, x < 17, y <= 16], [1, 2, 3], 4), [
            ('Jaws', .045), ('Hinge', .082), ('Upper grip', .063), ('Lower grip', .062)]
    assert state == 'screwdriver'
    return np.select([x < 11, x < 17, x < 21], [1, 2, 3], 4), [
        ('Tip', .023), ('Shaft', .032), ('Collar', .051), ('Grip', .077)]


def fit_display(parts, state):
    # Reuse the Hunter shelf pitch for these sprites. Keep the authored relief and pivot.
    if state in ('crystal', 'thwei_1'):
        sx, sy = 32 / 37, 1
    elif state == 'falcon_drone_emped':
        # The gallery relief starts 0.24075 tiles above the saved table origin.
        # A 64 px pitch keeps the drone below that edge at its two-pixel offset.
        sx = sy = 32 / 64
    elif state == 'wirescutter':
        sx = sy = 32 / 48
    else:
        return
    for part in parts:
        for key in ('min', 'max'):
            x, y, z = part[key]
            part[key] = [x * sx, y * sy, z]


def equipment(pool, src, state, frame=0):
    image = src.frame(RSI, state, frame=frame)
    suffix = 'Frame' + str(frame) if frame else ''
    pixels = np.asarray(image)
    mask = pixels[:, :, 3] > 0
    field, levels = sections(state, pixels)
    parts = []
    for i, (rect, region) in enumerate(rectangles(np.where(mask, field, 0))):
        label, z = levels[region-1]
        face = pool.crop(state.replace('_', '') + suffix + 'Facet' + str(i), image, rect)
        parts.append(box(label, rect, 0, z, '#FFFFFF', face))
    verify_top_projection(pool, parts, pixels, state)
    fit_display(parts, state)
    return parts


def author(check):
    src = Sources()
    pool = FixtureSurfaces('HunterKit',36864,53247,check,reuse_crops=True)
    rows = {e['id']:e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type')=='entity'}
    entries = []
    shapes = {}
    # Existing architecture models already own these variants.
    owners = {k for k in rows if k.startswith(OWNERS)}
    owners.difference_update({
        'CMUHunterShipPlacedCMUYautjaFalconDroneFalconDroneSouthOffset0x9',
        'CMUHunterShipPlacedCMUYautjaFalconDroneFalconDroneSouthOffset9x0',
        'CMUHunterShipPlacedCMUYautjaFalconDroneFalconDroneSouthOffsetNeg9x0',
        'CMUHunterShipPlacedCMUYautjaPolishingRagPolishingRagSouth',
        'CMUHunterShipPlacedCMUYautjaScrewdriverScrewdriverSouthOffset0xNeg4',
        'CMUHunterShipPlacedCMUYautjaToolbeltFilledUtilitybeltPredSouthOffset0x11',
    })
    for owner in sorted(owners):
        row = rows[owner]
        sprite = {**component_map(rows.get(row['parent'],{})).get('Sprite',{}),**component_map(row)['Sprite']}
        assert sprite['noRot'] and sprite['enableOverrideDir'] and sprite['overrideDir']=='South'
        layer, *overlay = sprite['layers']
        state = layer['state']
        if state == 'crystal':
            assert overlay == [dict(sprite=RSI, state='thwei_1', map=['enum.SolutionContainerLayers.Fill'], visible=False)]
            # The opaque filled layer entirely covers the base silhouette.
            base = np.asarray(src.frame(RSI, state))[:, :, 3]
            for i in range(4):
                assert np.array_equal(base, np.asarray(src.frame(RSI, 'thwei_1', frame=i))[:, :, 3])
        else:
            assert not overlay
        assert set(layer) <= {'state', 'map'} and sprite['sprite'] == RSI
        offset = sprite.get('offset','0,0')
        saved = tuple(map(float,offset.split(',')))
        aligned = tuple(round(n*32)/32 for n in saved)
        assert max(abs(a-b) for a,b in zip(saved,aligned)) < .00006
        poses = {}
        for pose in (state, 'thwei_1') if overlay else (state,):
            if pose not in shapes:
                delays = [.6, .1, .1, .1] if pose == 'thwei_1' else [1]
                frames = [dict(parts=equipment(pool, src, pose, i)) for i in range(len(delays))]
                shapes[pose] = dict(frames=frames, delays=delays)
            poses[pose] = shapes[pose]
        parts = poses[state]['frames'][0]['parts']
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner.removeprefix(OWNER),
                            label=state.replace('_',' '),status='draft',sourcePrototypes=[owner],
                            referencePrototype=owner,referenceRsi=RSI,referenceState=state,referenceDirection=0,
                            sourceDirections=1,sourcePinnedFacing=True,referenceTint='#FFFFFF',sourceSpriteOffset=offset,
                            groundOffset=aligned,placement='surface',parts=parts,
                            spriteStates=poses,
                            description='See SOURCES_MAP_HUNTERKIT.md for equipment artwork and placement.'))
    pool.finish()
    export_batch(MODEL,'author_map_hunterkit.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
