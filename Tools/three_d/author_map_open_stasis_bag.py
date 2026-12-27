"""Build the unlabelled, empty, unfolded stasis bag with its door open."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection
from planet_placed_glb_check import placed_meshes

RSI = '_RMC14/Objects/Medical/stasisbag.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_open_stasis_bag.yml'


def stock_frame():
    sources = Sources()
    closed = sources.frame(RSI, 'bodybag_closed')
    door = sources.frame(RSI, 'bodybag_open')
    return np.asarray(Image.alpha_composite(closed, door))


def model(pool, pixels):
    # First pixel of each seam, read down each column of the stock open frame.
    # The printed front panel retains the same depth as the closed cover.
    front = [32, 21, 20, 20, 19, 19, 18, 18, 18, 17, 17, 17, 17, 17, 17, 17,
             17, 17, 17, 17, 17, 17, 17, 18, 18, 18, 19, 19, 20, 21, 22, 23]
    rim = [32, 32, 32, 32, 32, 32, 32, 32, 32, 32, 32, 32, 32, 32, 32, 32,
           32, 32, 32, 32, 32, 32, 32, 32, 32, 12, 11, 10, 10, 11, 12, 16]
    y, x = np.indices((32, 32))
    field = np.where(y >= np.take(front, x), 1, 2)
    field[(y >= np.take(rim, x)) & (y < np.take(front, x))] = 3
    parts = cable_relief(pool, 'Open', pixels, field, [
        ('front panel', .214), ('exposed liner', .115), ('raised end flap', .245)])
    verify_top_projection(pool, parts, pixels, 'open stasis bag')
    return dict(type='cmu3DModel', id='CMU3DMapStasisBagOpen', label='Open stasis bag',
                status='draft', sourcePrototypes=[], referencePrototype='CMStasisBag',
                referenceRsi=RSI, referenceState='bodybag_open', sourceDirections=1,
                placement='surface', useEntityRotation=True, parts=parts,
                description='Empty storage with its door layer visible. See SOURCES_VEHICLE_INTERIORS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('OpenStasisBag', 52500, 53247, check)
    pixels = stock_frame()
    entry = model(pool, pixels)
    pool.finish()
    export_batch(MODEL, 'author_map_open_stasis_bag.py', [entry], check)
    roots, trace = placed_meshes(FIXTURE_OUTPUT / (entry['id'] + '.glb'), standalone=True)
    y, x = np.indices(pixels.shape[:2])
    probes = np.column_stack(((x.ravel() + .5 - 16) / 32, (y.ravel() + .5 - 16) / 32))
    _, sampled = trace(roots[None], probes, highest=True)
    actual = sampled.reshape(pixels.shape)
    painted = pixels[:, :, 3] > 0
    assert np.array_equal(actual[:, :, 3], pixels[:, :, 3])
    assert np.array_equal(actual[painted], pixels[painted])
