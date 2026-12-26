"""Author the dropped Sequoia beer can from its single-can RSI frame."""
import argparse
import math

import numpy as np

import build_models as bm
from author_loose_headgear import part
from author_redux_coverage import Sources
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces
from planet_placed_glb_check import placed_meshes

MODEL = bm.WORLD_SOURCE / 'cmu_map_sequoia_can.yml'
ID = 'CMU3DMapSequoiaBeerCan'
PROTO = 'RMCDrinkCanSequoiaBeer'
RSI = '_RMC14/Objects/Consumable/Drinks/beer_pack.rsi'


def can(pool, image):
    left, top, right, bottom = image.getbbox()
    assert (left, top, right, bottom) == (11, 5, 20, 26)
    center = (left + right) / 2
    cy = (16 - (top + bottom) / 2) / 32
    parts = []
    bands = [('Upper seam', 5, 6), ('Lid', 6, 7), ('Shoulder', 7, 9),
             ('Printed body', 9, 24), ('Lower seam', 24, 25), ('Foot', 25, 26)]
    for label, start, end in bands:
        x0, _, x1, _ = image.crop((0, start, 32, end)).getbbox()
        radius = (x1 - x0) / 2
        z = (2 * bottom - start - end) / 64
        for x in range(x0, x1):
            rect = (x, start, x + 1, end)
            strip = image.crop(rect)
            assert strip.getchannel('A').getextrema() == (255, 255)
            cx = (x + .5 - 16) / 32
            depth = math.sqrt(radius**2 - (x + .5 - center)**2) / 32
            half_height = (end - start) / 64
            color = '#%02X%02X%02X' % strip.getpixel((0, 0))[:3]
            parts.append(part(label, (cx, cy, z), (1/64, depth, half_height), color))
            ink = pool.crop(f'Band{start}X{x}', image, rect)
            parts.append(part(label + ' print', (cx, cy-depth-.0005, z),
                              (1/64, .0005, half_height), '#FFFFFF', surface=ink, surfaceAxis='XZ'))

    # The three-quarter source shows the scored top and tab. Carry their
    # colors onto the upward-facing metal inside its rolled edge.
    lid = pool.crop('LidDetail', image, (13, 6, 18, 9))
    parts.append(part('Scored lid and tab', ((center-16)/32, cy, (bottom-top)/32+.0002),
                      (2.4/32, 1.35/32, .0002), '#FFFFFF', surface=lid, surfaceAxis='XY'))
    return dict(type='cmu3DModel', id=ID, label='Sequoia beer can', status='draft',
                sourcePrototypes=[PROTO], referencePrototype=PROTO, referenceRsi=RSI, referenceState='icon',
                sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                placement='surface', parts=parts, spriteStates={'icon':dict(frames=[dict(parts=parts)], delays=[1])},
                description='Printed Sequoia beer can. See SOURCES_MAP_SEQUOIA_CAN.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    image = Sources().frame(RSI, 'icon')
    pool = FixtureSurfaces('SequoiaCan', 52546, 53247, check, reuse_crops=True)
    model = can(pool, image)
    pool.finish()
    export_batch(MODEL, 'author_map_sequoia_can.py', [model], check)
    y, x = np.indices((32, 32))
    probes = np.column_stack(((x.ravel()-15.5)/32, (25.5-y.ravel())/32))
    nodes, trace = placed_meshes(FIXTURE_OUTPUT / (ID + '.glb'), standalone=True)
    actual = trace(nodes[None], probes, front=True, highest=True)[1].reshape(32, 32, 4)
    stock = np.asarray(image)
    opaque = stock[:,:,3] > 0
    assert np.array_equal(actual[:,:,3], stock[:,:,3])
    assert np.array_equal(actual[opaque], stock[opaque])
