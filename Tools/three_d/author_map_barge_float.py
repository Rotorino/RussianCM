"""Build the two pontoons, steel crossbars and open lattice of the map barge float."""
import argparse
import math

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_barge_float.yml'
RSI = '_RMC14/Structures/Machines/hydro_tray.rsi'
STATE = 'hydro_tray'


def frame_parts(pool, image, frame):
    pixels = np.asarray(image)
    alpha = pixels[:, :, 3]
    y, x = np.indices(alpha.shape)
    parts = []
    name = 'Frame' + str(frame)

    def finish(label, key, mask, height):
        layer = Image.fromarray(np.where(mask[:, :, None], pixels, 0).astype(np.uint8))
        rect = layer.getbbox()
        surface = pool.crop(name + key, layer, rect)
        parts.append(box(label, rect, height - .0002, height, '#FFFFFF', surface))

    shadow = (alpha > 0) & (alpha < 255)
    tones = np.unique(pixels[shadow], axis=0)
    assert len(tones) == 1
    # XZ mapping samples the top texel on the upper face and the clear
    # texel underneath. A second painted face would double the shadow's alpha.
    swatch = Image.new('RGBA', (1, 2))
    swatch.putpixel((0, 0), tuple(tones[0]))
    ink = pool.crop(name + 'Shadow', swatch, (0, 0, 1, 2))
    for rect, _ in rectangles(shadow):
        # The shallow and deep water meshes at all 51 sites crest at .012.
        parts.append(dict(box('Water shadow', rect, .0128, .013, '#FFFFFF', ink), surfaceAxis='XZ'))
    rows = np.flatnonzero(np.all(alpha == 255, axis=1))
    floats = np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1)
    assert len(floats) == 2
    for i, run in enumerate(floats):
        top, bottom = int(run[0]), int(run[-1]) + 1
        body = box('Pontoon', (0, top, 32, bottom), 0, .18, '#8A8B8D')
        body['shape'] = 'CylinderX'
        parts.append(body)
        for row in run:
            distance = (2 * (row + .5 - top) / (bottom - top)) - 1
            crown = .09 * (1 + math.sqrt(1 - distance ** 2))
            finish('Pontoon paint', f'Pontoon{i}Row{row}', y == row, crown + .0004)

    lattice = (alpha == 255) & ~np.isin(y, rows)
    posts = lattice & (((x >= 10) & (x <= 11)) | ((x >= 20) & (x <= 21)))
    for label, key, selected, low, high in (
        ('Longitudinal rails', 'Rails', posts, .077, .158),
        ('Grate rim and crossbars', 'Grate', lattice & ~posts, .101, .148),
    ):
        for rect, _ in rectangles(selected):
            parts.append(box(label, rect, low, high, '#42484B'))
        finish(label + ' paint', key, selected, high + .0004)
    metal = np.where((alpha == 255)[:, :, None], pixels, 0)
    verify_top_projection(pool, [p for p in parts if p.get('surfaceAxis') == 'XY'], metal, name)
    return parts


def model(pool):
    source = Sources()
    source.frame(RSI, STATE)
    state = next(s for s in source.metadata[RSI]['states'] if s['name'] == STATE)
    delays = state['delays'][0]
    frames = [dict(parts=frame_parts(pool, source.frame(RSI, STATE, frame=i), i))
              for i in range(len(delays))]
    return dict(type='cmu3DModel', id='CMU3DMapBargeFloat', label='Barge float', status='draft',
                sourcePrototypes=['RMCBargeFloat', 'RMCHydroElectricGenerator'], referencePrototype='RMCBargeFloat',
                referenceRsi=RSI, referenceState=STATE, sourceDirections=1, sourceSpriteRotates=True,
                useEntityRotation=True, sourceSpriteOffset='0,0', parts=frames[0]['parts'],
                spriteStates={STATE:dict(frames=frames, delays=delays)},
                description='Twin pontoons and an open steel grating. See SOURCES_MAP_BARGE_FLOAT.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('BargeFloat', 43850, 43899, check)
    entry = model(pool)
    pool.finish()
    export_batch(MODEL, 'author_map_barge_float.py', [entry], check)
