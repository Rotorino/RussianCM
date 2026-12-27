"""Build the dropped ramen cup from its printed wrapper and foil rim."""
import argparse
import math

import numpy as np

import build_models as bm
from author_loose_headgear import part
from author_redux_coverage import Sources
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces
from planet_placed_glb_check import placed_meshes

MODEL = bm.WORLD_SOURCE / 'cmu_map_ramen_cups.yml'
RSI = 'Objects/Consumable/Food/snacks.rsi'
ID = 'CMU3DMapRamenCup'


def cup(pool):
    image = Sources().frame(RSI, 'ramen')
    assert image.getbbox() == (12, 11, 20, 23)
    # Center the inferred circular footprint on the painted print at (16,17).
    # The transform and the source frame retain their ordinary (16,16) pivot.
    _, top_row, _, bottom_row = image.getbbox()
    cy = (16 - (top_row+bottom_row)/2)/32
    parts = []
    # The original changes width at four rows. Wrap each vertical strip
    # around the inferred circular cross-section at that height.
    bands = [('foil lid', 11, 12, 3), ('rolled rim', 12, 14, 4),
             ('upper wrapper', 14, 17, 4), ('lower wrapper', 17, 22, 3),
             ('pressed foot', 22, 23, 2)]
    for label, top, bottom, radius in bands:
        z = (46-top-bottom)/64
        half_height = (bottom-top)/64
        for x in range(16-radius, 16+radius):
            rect = (x, top, x+1, bottom)
            strip = image.crop(rect)
            assert strip.getchannel('A').getextrema() == (255, 255)
            half_depth = math.sqrt(radius**2 - (x+.5-16)**2)/32
            cx = (x+.5-16)/32
            color = '#%02X%02X%02X' % strip.getpixel((0, 0))[:3]
            parts.append(part(label, (cx,cy,z), (1/64,half_depth,half_height), color))
            ink = pool.crop(f'Band{top}X{x}', image, rect)
            parts.append(part(label + ' print', (cx,cy-half_depth-.0005,z),
                              (1/64,.0005,half_height), '#FFFFFF', surface=ink, surfaceAxis='XZ'))
    return dict(type='cmu3DModel', id=ID, label='Cup ramen', status='draft',
                sourcePrototypes=['DrinkRamen','DrinkHellRamen','FoodPacketCupRamenTrash'],
                referencePrototype='DrinkRamen', referenceRsi=RSI, referenceState='ramen',
                sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=True,
                useEntityRotation=True, placement='surface', parts=parts,
                spriteStates={'ramen': dict(frames=[dict(parts=parts)], delays=[1])},
                description='Printed cup and foil rim from the dropped source sprite. See SOURCES_MAP_RAMEN_CUPS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('RamenCup', 52517, 53247, check, reuse_crops=True)
    model = cup(pool)
    pool.finish()
    export_batch(MODEL, 'author_map_ramen_cups.py', [model], check)
    y,x = np.indices((32,32))
    probes = np.column_stack(((x.ravel()-15.5)/32, (22.5-y.ravel())/32))
    roots, trace = placed_meshes(FIXTURE_OUTPUT / (ID+'.glb'), standalone=True)
    _, rgba = trace(roots[None], probes, front=True, highest=True)
    source = np.asarray(Sources().frame(RSI, 'ramen'))
    actual = rgba.reshape(source.shape)
    painted = source[:,:,3] > 0
    assert np.array_equal(actual[:,:,3], source[:,:,3])
    assert np.array_equal(actual[painted], source[painted])
    print(f'{int(painted.sum())} painted front samples matched')
