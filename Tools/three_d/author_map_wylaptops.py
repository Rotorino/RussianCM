# CMU14 - map fixture review.
"""Open research laptop with the objective-specific copper edge markings."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_wylaptops.yml'
ART = 'CMU14/Items/laptop.rsi'
OWNER = 'AU14ObjectiveItemWYLaptop'
STATE = 'laptop_off_objective'
ID = 'CMU3DMapResearchLaptop'


def model():
    image = Sources().frame(ART, STATE)
    parts = []
    # The icon unfolds the lid and keyboard. Keep each surface at 32 px/tile
    # and put the hinge at the seam between rows 13 and 14.
    for l, t, r, b, c in runs(image.crop((0, 0, 32, 14))):
        assert c[3] == 255
        recessed = t >= 6 and b <= 11 and l >= 9 and r <= 23
        y = .143 if recessed else .135
        parts.append(part('Glass' if recessed else 'Lid bezel',
                          [(l-16)/32, y, .04+(14-b)/32],
                          [(r-16)/32, .171, .04+(14-t)/32], '#%02X%02X%02X' % c[:3]))
    for l, t, r, b, c in runs(image.crop((0, 14, 32, 23))):
        assert c[3] == 255
        key = t >= 2 and b <= 5 and l >= 9 and r <= 23 and c[0] > 28
        parts.append(part('Raised key' if key else 'Keyboard deck',
                          [(l-16)/32, (4.5-b)/32, .006],
                          [(r-16)/32, (4.5-t)/32, .048 if key else .04], '#%02X%02X%02X' % c[:3]))
    # Low rubber pads keep the underside clear of raised tabletop grain.
    for x in (-.23, .23):
        for y in (-.09, .116):
            parts.append(part('Rubber pad', [x-.024, y-.02, 0], [x+.024, y+.02, .006], '#222222'))
    return dict(type='cmu3DModel', id=ID, status='draft', label='Research laptop',
                sourcePrototypes=[OWNER], referencePrototype=OWNER, referenceRsi=ART, referenceState=STATE,
                sourceDirections=1, useEntityRotation=True, placement='surface', parts=parts,
                description='See SOURCES_MAP_WYLAPTOPS.md.')


def author(check):
    export_batch(MODEL, 'author_map_wylaptops.py', [model()], check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
