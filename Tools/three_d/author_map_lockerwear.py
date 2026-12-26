"""Dropped protective lockerwear. Equipped poses stay with the clothing visualizer."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection


MODEL = bm.WORLD_SOURCE / 'cmu_map_lockerwear.yml'
SPRITES = {
    'CMArmorM3VLBallistics': '_RMC14/Objects/Clothing/OuterClothing/Armor/m3/vl.rsi',
    'CMWebbingBlack': '_RMC14/Objects/Clothing/Webbing/webbing_black.rsi',
    'RMCArmorHelmetM10CMBVisorSWAT': '_RMC14/Objects/Clothing/Head/Helmets/CMB/cmb_helmet.rsi',
    'RMCArmorHelmetPMCBlack': '_RMC14/Objects/Clothing/Head/PMC/black_cap.rsi',
    'RMCArmorTMCCAlt': '_RMC14/Objects/Clothing/OuterClothing/Misc/TMCC_alt.rsi',
    'RMCArmorVest': '_RMC14/Objects/Clothing/OuterClothing/Armor/armored_vest.rsi',
    'RMCHandsVeteranPMC': '_RMC14/Objects/Clothing/Hands/Gloves/pmc.rsi',
}
LIGHT = '_RMC14/Objects/Clothing/OuterClothing/Armor/armor_overlays.rsi'
LAMP = ('CMArmorM3VLBallistics', 'RMCArmorTMCCAlt')


def relief(proto):
    y, x = np.indices((32, 32))
    field = np.ones((32, 32), int)
    if proto == 'CMWebbingBlack':
        field[(y > 13) & (y < 24)] = 2
        field[(y > 16) & (y < 21) & (x > 11) & (x < 19)] = 3
        return field, [('Straps', .009), ('Belt', .018), ('Clasp', .023)]
    if proto == 'RMCHandsVeteranPMC':
        field[(y > 10) & (y < 20)] = 2
        return field, [('Fingers', .008), ('Palm', .015)]
    if 'Helmet' in proto:
        cap = proto.endswith('PMCBlack')
        radius = (x - (16 if cap else 15))**2 + (y - (14 if cap else 15))**2
        field[radius <= (10 if cap else 20)] = 2
        field[radius <= (5 if cap else 9)] = 3
        return field, [('Rim', .013), ('Band', .036 if cap else .065), ('Crown', .048 if cap else .091)]
    field[(y >= 12) & (y < 19)] = 2
    field[(y >= 14) & (y < 17) & (x >= 13) & (x < 18)] = 3
    field[(x >= 20) & (x < 23) & (y >= 7) & (y < 12)] = 4
    return field, [('Harness', .017), ('Torso', .038), ('Front panel', .049), ('Lamp', .055)]


def models(pool):
    source = Sources()
    for owner, rsi in SPRITES.items():
        default = 'webbing' if owner == 'CMWebbingBlack' else 'icon'
        base = source.frame(rsi, default)
        if owner in LAMP:
            base = Image.alpha_composite(base, source.frame(LIGHT, 'lamp-off'))
        poses = {}
        for state in ((default, 'lamp-on') if owner in LAMP else (default,)):
            delays = [1]
            if state == 'lamp-on':
                delays = next(e for e in source.metadata[LIGHT]['states'] if e['name'] == state)['delays'][0]
            frames = []
            for i in range(len(delays)):
                image = Image.alpha_composite(base, source.frame(LIGHT, state, 0, i)) if state == 'lamp-on' else base
                name = owner + ('Lit' + (str(i) if i else '') if state == 'lamp-on' else '')
                parts = cable_relief(pool, name, np.array(image), *relief(owner))
                verify_top_projection(pool, parts, np.asarray(image), owner + state)
                frames.append(dict(parts=parts))
            poses[state] = dict(frames=frames, delays=delays)
        yield dict(type='cmu3DModel', id='CMU3DMapLockerWear' + owner, label=owner + ' dropped', status='draft',
                   sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi, referenceState=default,
                   sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                   placement='surface', parts=poses[default]['frames'][0]['parts'], spriteStates=poses,
                   description='Dropped clothing. See SOURCES_MAP_LOCKERWEAR.md.')


def author(check):
    pool = FixtureSurfaces('LockerWear', 36864, 53247, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_lockerwear.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
