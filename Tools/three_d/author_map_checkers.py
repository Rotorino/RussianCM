# CMU14 - saved fixture artwork and contact validation.
"""The dropped checkerboard icon, independent of the tabletop game UI."""
import argparse
from PIL import Image

import build_models as bm
from author_redux_coverage import part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_checkers.yml'
ART = 'Objects/Fun/Tabletop/chessboard.rsi'
STATE = 'chessboard'
ID = 'CMU3DMapCheckerBoard'


def model():
    image = Image.open(bm.ROOT / 'Resources/Textures' / ART / (STATE + '.png')).convert('RGBA')
    assert image.size == (18, 18)

    def pixel(x, y):
        r, g, b, alpha = image.getpixel((x, y))
        assert alpha == 255
        return f'#{r:02X}{g:02X}{b:02X}'

    parts = [part('Board and rim', [-9/32, -9/32, 0], [9/32, 9/32, .022], pixel(0, 0))]
    for y in range(1, 17, 2):
        for x in range(1, 17, 2):
            cells = [(i, j, pixel(i, j)) for i in (x, x+1) for j in (y, y+1)]
            color, = {v for i, j, v in cells if v not in ('#000000', '#FFFFFF')}
            parts.append(part('Inlay', [(x-9)/32, (7-y)/32, .022], [(x-7)/32, (9-y)/32, .025], color))
            for i, j, v in cells:
                if v != color:
                    parts.append(part('Counter', [(i-9)/32, (8-j)/32, .025],
                                      [(i-8)/32, (9-j)/32, .037], v, shape='CylinderZ'))
    return dict(type='cmu3DModel', id=ID, label='Checkerboard and counters', status='draft',
                sourcePrototypes=['CheckerBoard'], referencePrototype='CheckerBoard',
                referenceRsi=ART, referenceState=STATE, sourceDirections=1, placement='surface',
                parts=parts, description='See SOURCES_MAP_CHECKERS.md.')


def author(check):
    export_batch(MODEL, 'author_map_checkers.py', [model()], check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
