# CMU14 - saved fixture artwork and contact validation.
"""Loose fresh and baked banana peels with a curled stem."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_gym import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_bananapeels.yml'
ART = 'Objects/Specific/Hydroponics/banana.rsi'
PROFILES = {'TrashBananaPeel':'peel','TrashBakedBananaPeel':'baked-peel'}


def geometry(image):
    for l,t,r,b,c in runs(image):
        stem = b<=12
        if stem:
            base = max(0,(12-b)*.014)
            top = .04+(12-t)*.014
        else:
            base = .009 if b>=20 else 0
            top = .04 if l<21 and r>10 else .025
        label = 'Stem' if stem else 'Flap'
        yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,base],
                   [(r-16)/32,(16-t)/32,top],'#%02X%02X%02X' % c[:3])


    # The tip meets the stem diagonally. Bridge the shared corner below texel centers.
    c = image.getpixel((17,9))
    yield part('Stem curl', [.022,.211,.03], [.041,.228,.052], '#%02X%02X%02X' % c[:3])


def author(check):
    src = Sources()
    models = []
    for owner,state in PROFILES.items():
        parts = list(geometry(src.frame(ART,state)))
        models.append(dict(type='cmu3DModel',id='CMU3DMapPeel'+owner,
                 label=owner,status='draft',referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=ART,
                 referenceState=state,sourceDirections=1,sourceSpriteRotates=True,
                 sourceSpriteOffset='0,0',useEntityRotation=True,placement='surface',parts=parts,
                 spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                 description='See SOURCES_MAP_BANANAPEELS.md for the inferred stem curvature.'))
    export_batch(MODEL,'author_map_bananapeels.py',models,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
