# CMU14 - map fixture review.
"""Unclothed stock shop fittings with a two-footed support stand."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

MODEL = bm.WORLD_SOURCE / 'cmu_map_displayforms.yml'
OWNER = 'Mannequin'
ART = 'Structures/Decoration/mannequin.rsi'
STATE = 'mannequin'
IDS = ['CMU3DMapDisplayForm' + name for name in ('South', 'North', 'East', 'West')]


def shapes(image, direction):
    center = (image.getbbox()[0] + image.getbbox()[2]) / 2
    for x, y, r, b, color in runs(image):
        assert color[3] == 255
        mid = (y+b)/2
        if mid >= 31:
            label, depth = 'Stand foot', .078
        elif mid >= 24:
            label, depth = 'Support rod', .018
        else:
            label = 'Shoulder' if mid < 11 else 'Waist' if 15 <= mid < 19 else 'Torso'
            half = .094 if label == 'Shoulder' else .086 if label == 'Waist' else .125
            if direction >= 2:
                half *= 1.25
            distance = abs((x+r)/2-center)
            depth = max(.027, half - .0035 * distance**2)
        yield part(label, [(x-16)/32, -depth, (32-b)/32], [(r-16)/32, depth, (32-y)/32],
                   '#%02X%02X%02X' % color[:3])


def models():
    src = Sources()
    for direction, name in enumerate(IDS):
        yield dict(type='cmu3DModel', id=name, status='draft', label='Shop dress form',
                   sourcePrototypes=[OWNER] if direction == 0 else [], referencePrototype=OWNER,
                   referenceRsi=ART, referenceState=STATE, sourceDirections=4,
                   referenceDirection=direction, directionalModels=IDS, useEntityRotation=True,
                   yawOffset=RSI_YAW_OFFSET[direction], placement='floor',
                   parts=list(shapes(src.frame(ART, STATE, direction), direction)),
                   description='Empty dress form. See SOURCES_MAP_DISPLAYFORMS.md.')


def author(check):
    export_batch(MODEL, 'author_map_displayforms.py', models(), check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
