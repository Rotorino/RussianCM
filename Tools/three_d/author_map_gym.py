# CMU14 - unpowered registers and hand weights.
"""Dropped hand weights with stepped iron plates."""
import argparse
from copy import deepcopy
from math import sqrt

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_gym.yml'
WEIGHTS = 'CMU14/Objects/Tools/dumbbell.rsi'
PROFILES = {'CMUDumbbell': 'icon', 'CMUDumbbellAlt': 'icon-alt'}


def hand_weight(image):
    # Keep each iron plate's painted width. Round the plate through the
    # vertical axis using the radius at the center of each source run.
    for l,t,r,b,c in runs(image):
        handle = 13<=l and r<=20
        radius = 1 if handle else 4
        distance = max(0,abs((t+b)/2-15)-.5)
        depth = sqrt(max(.25,radius**2-distance**2))/32
        name = 'Grip' if handle else 'Plate'
        yield part(f'{name} {l}.{t}', [(l-16)/32,(16-b)/32,.125-depth],
                   [(r-16)/32,(16-t)/32,.125+depth], '#%02X%02X%02X' % c[:3])


def author(check):
    src = Sources()
    models = []
    for owner, state in PROFILES.items():
        art = WEIGHTS
        src.frame(art,state)
        poses = {}
        for name in [state]:
            entry = next(e for e in src.metadata[art]['states'] if e['name']==name)
            delays = entry.get('delays',[[1]])[0]
            shape = hand_weight
            frames = [dict(parts=list(shape(src.frame(art,name,0,i)))) for i in range(len(delays))]
            poses[name] = dict(frames=frames,delays=delays)
        models.append(dict(type='cmu3DModel',id='CMU3DMapGym'+owner,label=owner,status='draft',
            referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,referenceState=state,
            sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',useEntityRotation=True,
            placement='surface',parts=deepcopy(poses[state]['frames'][0]['parts']),
            spriteStates=poses,description='See SOURCES_MAP_GYM.md for the inferred cross-sections and suspension.'))
    export_batch(MODEL,'author_map_gym.py',models,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
