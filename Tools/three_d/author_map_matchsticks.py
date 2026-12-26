# CMU14 - map fixture review.
"""Matchstick, charred remnant and three stock burn-state frames."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_matchsticks.yml'
ART = 'Objects/Tools/matches.rsi'
OWNER = 'Matchstick'
STATE = 'match_unlit'
ON = 'match_lit'
BURNT = 'match_burnt'
ID = 'CMU3DMapMatchstick'


def shapes(image, state):
    for l, t, r, b, c in runs(image):
        assert c[3] == 255
        low = 0
        if state == ON and c[0] > 180 and t < 15:
            label = 'Flame'
            low = .023 + .009 * max(0, 13-b)
            high = .054 + .014 * max(0, 15-t)
        elif state == BURNT:
            label = 'Charred tip' if t < 16 else 'Bent stem'
            high = .028 if t < 16 else .019
        else:
            label = 'Match head' if state == STATE and t < 14 else 'Wood splint'
            high = .036 if label == 'Match head' else .024
        if state == STATE:
            # Rounded head and heel touch the surface. The slimmer shaft
            # clears shallow seams in the plank tabletop beneath the match.
            low = 0 if t in (12, 13, 19, 20) else .004
        yield part(label, [(l-16)/32, (16-b)/32, low], [(r-16)/32, (16-t)/32, high],
                   '#%02X%02X%02X' % c[:3])


def model():
    src = Sources()
    states = {}
    for state in (STATE, ON, BURNT):
        delays = [.2]*3 if state == ON else [1]
        frames = [dict(parts=list(shapes(src.frame(ART, state, 0, i), state))) for i in range(len(delays))]
        states[state] = dict(frames=frames, delays=delays)
    return dict(type='cmu3DModel', id=ID, label='Matchstick', status='draft',
                sourcePrototypes=[OWNER], referencePrototype=OWNER, referenceRsi=ART, referenceState=STATE,
                sourceDirections=1, sourceSpriteOffset='0,0', useEntityRotation=True, sourceSpriteRotates=True,
                parts=deepcopy(states[STATE]['frames'][0]['parts']), spriteStates=states, placement='surface',
                description='See SOURCES_MAP_MATCHSTICKS.md.')


def author(check):
    export_batch(MODEL, 'author_map_matchsticks.py', [model()], check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
