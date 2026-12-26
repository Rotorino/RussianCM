"""Dropped protective workwear. Equipped poses stay with the clothing visualizer."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from author_loose_tools import box
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection


MODEL = bm.WORLD_SOURCE / 'cmu_map_workwear.yml'
SPRITES = {
    'AU14JungleM10Helmet': 'CMU14/Clothing/JungleHats/m10helmet.rsi',
    'RMCArmorHelmetPMCCorporateHybrisa': '_RMC14/Objects/Clothing/Head/PMC/hybrisa.rsi',
    'RMCArmorSecurity': '_RMC14/Objects/Clothing/OuterClothing/Armor/security_armor.rsi',
    'RMCHelmetWelding': '_RMC14/Objects/Clothing/Head/Helmets/welding_helmet.rsi',
    'RMCHoodBioWeYaAlt': '_RMC14/Objects/Clothing/Head/Helmets/biohelmet_weya_alt.rsi',
    'RMCWeldingGoggles': '_RMC14/Objects/Clothing/Eyes/Glasses/welding_goggles.rsi',
}
WELDING = ('RMCWeldingGoggles', 'RMCHelmetWelding')


def profile(proto, active):
    y, x = np.indices((32, 32))
    field = np.ones((32, 32), int)
    if proto == 'RMCWeldingGoggles':
        field[(y >= 13) & (x <= 20)] = 2
        field[(y >= 15) & (y <= (17 if active else 16)) &
              (((x >= 9) & (x <= 11)) | ((x >= 15) & (x <= 18)))] = 3
        return field, [('Strap', .018), ('Rim', .062), ('Lenses', .055)]
    if proto == 'RMCHelmetWelding':
        field[(x >= 9) & (x <= 22) & (y <= (27 if active else 19))] = 2
        field[(x >= 10) & (x <= 21) & (y <= (25 if active else 16))] = 3
        field[(x >= 11) & (x <= 20) & (y >= (17 if active else 11)) & (y <= (21 if active else 12))] = 4
        return field, [('Strap', .021), ('Shell rim', .085), ('Face shield', .142), ('Filter frame', .156)]
    if proto == 'RMCArmorSecurity':
        field[(y >= 13) & (y <= 17)] = 2
        field[(y >= 14) & (y <= 16) & (x >= 14) & (x <= 17)] = 3
        return field, [('Harness', .024), ('Torso', .062), ('Front panel', .079)]
    if proto == 'RMCHoodBioWeYaAlt':
        field[(x >= 12) & (x <= 20) & (y <= 17)] = 2
        field[(x >= 13) & (x <= 19) & (y >= 14) & (y <= 16)] = 3
        return field, [('Skirt', .035), ('Hood', .111), ('Viewing panel', .123)]
    center = 15
    field[(x - center) ** 2 + (y - 15) ** 2 <= 20] = 2
    field[(x - center) ** 2 + (y - 14) ** 2 <= 10] = 3
    field[(y == (15 if proto == 'AU14JungleM10Helmet' else 13)) & (np.abs(x - center) <= 4)] = 4
    return field, [('Rim', .048), ('Shell', .12), ('Crown', .161), ('Trim', .168)]


def models(pool):
    source = Sources()
    for proto, rsi in SPRITES.items():
        base = source.frame(rsi, 'icon')
        poses = {}
        for state in (('icon', 'icon-on') if proto in WELDING else ('icon',)):
            active = state == 'icon-on'
            image = Image.alpha_composite(base, source.frame(rsi, state)) if active else base
            shell = np.array(image)
            visor = (shell[:, :, 3] > 0) & (shell[:, :, 3] < 255)
            shell[visor] = 0
            parts = cable_relief(pool, proto + ('On' if active else 'Off'), shell,
                                 *profile(proto, active))
            if visor.any():
                # Leave the lens aperture open under the partially transparent face.
                assert proto == 'RMCArmorHelmetPMCCorporateHybrisa'
                lens = np.zeros_like(shell)
                lens[visor] = np.asarray(image)[visor]
                face = Image.fromarray(lens)
                rect = face.getbbox()
                surface = pool.crop('HybrisaLens', face, rect)
                parts.append(box('Visor', rect, .082, .086, '#FFFFFF', surface))
            verify_top_projection(pool, parts, np.asarray(image), proto + state)
            poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
        yield dict(type='cmu3DModel', id='CMU3DMap' + proto, label=proto + ' dropped', status='draft',
                   sourcePrototypes=[proto], referencePrototype=proto, referenceRsi=rsi, referenceState='icon',
                   sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                   placement='surface', parts=poses['icon']['frames'][0]['parts'], spriteStates=poses,
                   description='Dropped workwear. See SOURCES_MAP_WORKWEAR.md.')


def author(check):
    pool = FixtureSurfaces('Workwear', 52895, 53247, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_workwear.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
