# CMU14 - map fixture review.
"""Candelabra with the two original handheld-light frames."""
import argparse
from copy import deepcopy

from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_candelabras.yml'
ART = '_RMC14/Objects/Tools/Light/candelabra.rsi'
STATE = 'candelabra'
ON = 'candelabra-on'
OWNER = 'RMCLampCandelabra'
ID = 'CMU3DMapCandelabra'


def shapes(image):
    for l, t, r, b, color in runs(image):
        assert color[3] == 255
        x = abs((l+r)/2 - 15.5)
        if t >= 25:
            label, depth = 'Flared foot', max(.032, .14 - .004*x*x)
        elif t >= 22:
            label, depth = 'Stem', .044
        elif t < 8:
            label, depth = 'Flame', .019
        elif b <= 17:
            label, depth = 'Candle', .04 if r-l >= 2 else .029
        else:
            label, depth = 'Arm', .064 if x < 2 else .034
        yield part(label, [(l-16)/32, -depth, (29-b)/32], [(r-16)/32, depth, (29-t)/32],
                   '#%02X%02X%02X' % color[:3])


def model():
    src = Sources()
    body = src.frame(ART, STATE)
    base = list(shapes(body))
    frames = [dict(parts=list(shapes(Image.alpha_composite(body, src.frame(ART, ON, 0, i))))) for i in range(2)]
    states = {STATE: dict(frames=[dict(parts=deepcopy(base))], delays=[1]),
              ON: dict(frames=frames, delays=[.2, .2])}
    return dict(type='cmu3DModel', id=ID, status='draft', label='Candelabra',
                sourcePrototypes=[OWNER], referencePrototype=OWNER, referenceRsi=ART, referenceState=STATE,
                sourceDirections=1, useEntityRotation=True, sourceSpriteRotates=True, sourceSpriteOffset='0,0',
                placement='surface', parts=base, spriteStates=states, description='See SOURCES_MAP_CANDELABRAS.md.')


def author(check):
    export_batch(MODEL, 'author_map_candelabras.py', [model()], check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
