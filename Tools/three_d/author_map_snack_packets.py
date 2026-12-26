"""CMU14: closed snack packaging and discarded printed wrappers."""
import argparse
from PIL import Image
import yaml

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_snack_packets.yml'
SOURCE = bm.ROOT / 'Resources/Prototypes/_RMC14/Entities/Objects/Consumables/Food'
RSI = '_RMC14/Objects/Consumable/Food/packaged.rsi'
BAGS = {'kepler_chips', 'kepler_flame', 'wy_pepper', 'hunk'}
MEALS = {'packaged-burrito', 'packaged-hotdog', 'burger'}
BARS = {'barcardine', 'boonie', 'chunk', 'eat_bar'}


def relief(image, state, empty):
    mask = np.asarray(image)[:, :, 3] > 0
    left, top, right, bottom = image.getbbox()
    y, x = np.indices(mask.shape)
    edge_x = np.minimum(x-left, right-1-x)
    edge_y = np.minimum(y-top, bottom-1-y)
    if empty:
        # Crimped and folded film. Keep disconnected scraps separate.
        field = np.where((x + 2*y)//4 % 3 == 1, 13, 6)
    elif state in BAGS:
        # A filled pillow bag tapers to the side folds and crimped end seams.
        field = np.where(edge_y < 2, 12, np.where(edge_x < 2, 34, 78))
    elif state in MEALS:
        field = np.where(np.minimum(edge_x, edge_y) < 2, 10, 66)
    else:
        # Bar wrappers close at either end around a solid rectangular core.
        field = np.where(edge_x < 2, 10, np.where(edge_y == 0, 30, 51))
    return np.where(mask, field, 0)


def geometry(uid, image, state, empty, pool):
    field = relief(image, state, empty)
    pixels = np.asarray(image)
    parts = []
    for rect, mm in rectangles(field):
        left, top, right, bottom = rect
        patch = pixels[top:bottom, left:right]
        assert (patch[:,:,3] > 0).all()
        side = '#%02X%02X%02X' % tuple(int(np.median(channel)) for channel in patch[:,:,:3].transpose(2,0,1))
        lo = [(left-16)/32, (16-bottom)/32, 0]
        hi = [(right-16)/32, (16-top)/32, mm/1000]
        parts.append(part('Folded film' if empty else 'Filled pack and seams', lo,
                          [hi[0],hi[1],hi[2]-.001],side))
    # One printed sheet per physical tier. Its transparent cutouts expose the
    # lower seams, with closed sidewalls supplied by the bounded solids above.
    for mm in sorted(set(field.ravel()) - {0}):
        printed = pixels.copy()
        printed[field != mm] = 0
        image_tier = Image.fromarray(printed)
        left, top, right, bottom = rect = image_tier.getbbox()
        surface = pool.crop(uid+f'Print{mm}', image_tier, rect)
        parts.append(part('Original package print', [(left-16)/32,(16-bottom)/32,mm/1000-.001],
                          [(right-16)/32,(16-top)/32,mm/1000], '#FFFFFF',surface=surface,surfaceAxis='XY'))
    return parts


def models(pool):
    src = Sources()
    canonical = bm.WORLD_SOURCE / 'garrison_food_extra_cloud.yml'
    existing = {uid for model in yaml.load(canonical.read_bytes(),Loader=yaml.CSafeLoader)
                for uid in model.get('sourcePrototypes',[])}
    files = sorted(SOURCE.glob('*.yml'))
    for path in files:
        for proto in load_yaml(path.read_text(encoding='utf-8')):
            parent = proto.get('parent')
            if parent not in ('RMCFoodSnackBase','RMCFoodPacketTrash'):
                continue
            uid = proto['id']
            if uid in existing:
                continue
            sprite = component_map(proto).get('Sprite', {})
            state = sprite.get('state')
            empty = parent == 'RMCFoodPacketTrash'
            if not state or not empty and state not in BAGS | MEALS | BARS:
                continue
            assert sprite.get('sprite', RSI) == RSI
            image = src.frame(RSI, state)
            parts = geometry(uid, image, state, empty, pool)
            yield dict(type='cmu3DModel', id='CMU3DMap'+uid, label=proto['name'], status='draft',
                       sourcePrototypes=[uid],referenceRsi=RSI,referenceState=state,
                       sourceSpriteOffset=[0,0],sourceSpriteRotates=True,placement='surface',parts=parts,
                       spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                       description='Printed food packaging with source footprint. See SOURCES_MAP_SNACK_PACKETS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('SnackPackets', 37800, 38000, check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_snack_packets.py', entries, check)
