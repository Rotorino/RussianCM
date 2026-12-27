"""Author the paired loose combat, jack and snow boots from the dropped icons."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_field_boots.yml'
FAMILIES = {'black': ('CMBootsBlack', 'RMCBootsSPPBlackFilled', 'RMCBootsCorporate'),
            'jackboots': ('RMCShoesJackboots',), 'swat': ('RMCShoesSnow',),
            'thigh': ('CMBootsThigh',),
            'jungle': ('CMBootsJungleFilled',),
            'au_jungle': ('AU14BootsJungle',),
            'cbrn': ('RMCBootsCBRN',),
            'rmc': ('RMCBootsRoyal', 'RMCBootsRoyalFilled')}


def models(pool):
    sources = Sources()
    y, x = np.indices((32, 32))
    for folder, prototypes in FAMILIES.items():
        rsi = ('CMU14/Clothing/Shoes/jungleboots.rsi' if folder == 'au_jungle' else
               '_RMC14/Objects/Clothing/Shoes/Boots/' + folder + '.rsi')
        base = sources.frame(rsi, 'icon')
        left, top, right, _ = base.getbbox()
        # The rear boot stands higher and to the left of the front boot.
        # Follow each opening and toe separately across the shared silhouette.
        front = x >= (left + right) // 2 + 2 - np.maximum(0, y - top - 10) // 2
        row = y - top - front * 2
        lum = np.asarray(base)[:, :, :3].astype(int).sum(axis=2)
        shapes = [('Outer sole', .043), ('Toe box', .093), ('Instep', .138),
                  ('Shaft', .203), ('Padded collar', .229), ('Collar hollow', .153),
                  ('Occupied sheath', .211)]
        region = np.select([row < 4, row < 9, row < 12, row < 15], [5, 4, 3, 2], default=1)
        region[(row >= 1) & (row <= 3) & (lum < np.percentile(lum[np.asarray(base)[:, :, 3] > 0], 35))] = 6
        states = {}
        for state in (('icon',) if folder == 'swat' else ('icon', 'filled')):
            image = base if state == 'icon' else Image.alpha_composite(base, sources.frame(rsi, state))
            if state == 'filled':
                assert np.array_equal(np.asarray(image), np.asarray(sources.frame(rsi, state)))
            pixels = np.asarray(image)
            selected = region.copy()
            changed = (pixels != np.asarray(base)).any(axis=2)
            selected[changed] = 7
            parts = cable_relief(pool, folder.title()+state.title(), pixels, selected, shapes)
            verify_top_projection(pool, parts, pixels, folder+' '+state)
            states[state] = dict(frames=[dict(parts=parts)], delays=[1])
        yield dict(type='cmu3DModel', id='CMU3DMap'+prototypes[0], status='draft',
                   label={'black':'Black combat boots','jackboots':'Jackboots','swat':'Snow boots',
                          'thigh':'Thigh boots', 'au_jungle':'Jungle boots', 'jungle':'Jungle combat boots',
                          'rmc':'Royal boots', 'cbrn':'CBRN boots'}[folder],
                   sourcePrototypes=list(prototypes), referencePrototype=prototypes[0],
                   referenceRsi=rsi, referenceState='icon', sourceDirections=1, sourceSpriteOffset='0,0',
                   sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                   parts=states['icon']['frames'][0]['parts'], spriteStates=states,
                   description='Paired dropped boots. See SOURCES_MAP_FIELD_BOOTS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('FieldBoots', 47900, 47999, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_field_boots.py', entries, check)
