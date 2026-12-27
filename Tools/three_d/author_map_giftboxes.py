# CMU14 - map fixture review.
"""Stock reusable present container with a looped bow and folded wrapping."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_giftboxes.yml'
ART = 'Objects/Decoration/present.rsi'
OWNER = 'Present'
STATE = 'present'
ID = 'CMU3DMapWrappedPresent'


def shapes(image):
    for l, t, r, b, c in runs(image):
        assert c[3] == 255
        bow = b <= 11
        label = 'Ribbon loop' if bow else 'Folded wrapping' if l >= 22 else 'Box lid'
        yield part(label, [(l-16)/32, (16-b)/32, .144 if bow else 0],
                   [(r-16)/32, (16-t)/32, .171 if bow else .18], '#%02X%02X%02X' % c[:3])


def model():
    parts = list(shapes(Sources().frame(ART, STATE)))
    return dict(type='cmu3DModel', id=ID, label='Wrapped present', status='draft',
                sourcePrototypes=[OWNER], referencePrototype=OWNER, referenceRsi=ART, referenceState=STATE,
                sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                placement='surface', parts=parts, spriteStates={STATE: dict(frames=[dict(parts=deepcopy(parts))],
                                                                         delays=[1])},
                description='See SOURCES_MAP_GIFTBOXES.md.')


def author(check):
    export_batch(MODEL, 'author_map_giftboxes.py', [model()], check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
