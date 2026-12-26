"""Build the two floor-mounted monorail sections from their four native views."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_monorail.yml'
RSI = '_RMC14/Structures/catwalk.rsi'
DIRECTIONS = ('South', 'North', 'East', 'West')


def track_parts(pool, name, image):
    pixels = np.asarray(image)
    shade = pixels[:, :, 0]
    visible = pixels[:, :, 3] != 0
    assert set(np.unique(shade[visible])) == {28, 54, 70, 95, 105}
    parts = []
    # The deck carries two broad running strips and a narrower central guide.
    # Only the body layer fills the full footprint of the diagonal print.
    for label, mask, bottom, top, color in (
            ('Bed', visible, 0, .046, '#464646'),
            ('Running strips', visible & (shade == 105), .046, .072, '#696969'),
            ('Guide', visible & np.isin(shade, [54, 95]), .046, .096, '#363636')):
        for rect, _ in rectangles(mask):
            parts.append(box(label, rect, bottom, top - .001, color))
        finish = Image.fromarray(np.where(mask[:, :, None], pixels, 0).astype(np.uint8))
        rect = finish.getbbox()
        texture = pool.crop(name + label.replace(' ', ''), finish, rect)
        parts.append(box(label + ' finish', rect, top - .001, top, '#FFFFFF', texture))
    verify_top_projection(pool, parts, pixels, name)
    return parts


def tracks(pool):
    source = Sources()
    for section in ('Straight', 'Bend'):
        prototype = 'RMCMonorail' + section
        state = 'monorail' + section
        ids = ['CMU3DMapMonorail' + section + direction for direction in DIRECTIONS]
        for index, direction in enumerate(DIRECTIONS):
            parts = track_parts(pool, section + direction, source.frame(RSI, state, index))
            yield dict(type='cmu3DModel', id=ids[index], label='Monorail ' + section + ' ' + direction,
                       status='draft', sourcePrototypes=[prototype] if index == 0 else [],
                       referencePrototype=prototype, referenceRsi=RSI, referenceState=state,
                       directionalModels=ids, referenceDirection=index, sourceDirections=4,
                       sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                       yawOffset=RSI_YAW_OFFSET[index], parts=parts,
                       spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                       description='Floor-mounted monorail bed, running strips and guide. See SOURCES_MAP_MONORAIL.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('Monorail', 41460, 41499, check)
    models = list(tracks(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_monorail.py', models, check)
