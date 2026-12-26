# CMU14 - saved fixture artwork and contact validation.
"""Dropped synthetic reset keys, with the switched overlay composited over the base."""
import argparse

import build_models as bm
from PIL import Image
from author_map_shipclinic import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_synthkeys.yml'
PREFIX = 'CMU3DMapTravelKit'
RSI = '_RMC14/Objects/Devices/synth_reset_key.rsi'
KEYS = {
    'RMCSynthResetKey': (RSI, 'reset_key'),
    'RMCSynthResetKeySeegson': (RSI, 'seeg_reset_key'),
}


def key_image(source, art, state):
    if state.endswith('_on'):
        return Image.alpha_composite(source.frame(art, state[:-3]), source.frame(art, state))
    return source.frame(art, state)


def geometry(image):
    cells = rectangles(image)
    depth = max(top for *_, top in cells)

    def height(level):
        return round(.052 + .039 * level / depth, 6) if level else 0

    for l, t, r, b, color, base, top in cells:
        label = 'Raised detail' if base else 'Housing'
        yield part(f'{label} {l}.{t}.{top}', [(l-16)/32, (16-b)/32, height(base)],
                   [(r-16)/32, (16-t)/32, height(top)], '#%02X%02X%02X%02X' % color)


def models():
    source=Sources()
    for owner,(art,state) in KEYS.items():
        poses = {}
        for name in (state, state + '_on'):
            relief = list(geometry(key_image(source, art, name)))
            poses[name] = dict(frames=[dict(parts=relief)], delays=[1])
        parts = poses[state]['frames'][0]['parts']
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState=state,sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates=poses,
                   description='See SOURCES_MAP_SYNTHKEYS.md for the source item.')


def author(check):
    export_batch(MODEL,'author_map_synthkeys.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
