# CMU14 - saved fixture artwork and contact validation.
"""Dropped items with their original artwork and original container states."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_smallbottles.yml'
PREFIX = 'CMU3DMapHeadwear'
BOTTLES = {
    'CMFireExtinguisherPortable': ('_RMC14/Objects/fire_extinguisher_mini.rsi','minife0','minife1'),
    'RMCDrinkWEYABugJuice': ('_RMC14/Objects/Consumable/Drinks/WEYADrinks/weya_bug_juice.rsi','icon','icon_open'),
}


def geometry(image, owner):
    for l,t,r,b,color in runs(image):
        if owner == 'CMFireExtinguisherPortable':
            if b <= 16:
                label, height = ('Handle',.064) if t<11 else ('Neck',.104)
            else:
                label = 'Cylinder'
                height = .064 + .107 * max(0, 1-(((l+r)/2-15)/4)**2)**.5
        else:
            label = 'Cap' if b <= 10 else 'Neck' if b <= 14 else 'Bottle'
            radius = .05 if b <= 14 else .106
            height = .042 + radius * max(0, 1-(((l+r)/2-15.5)/3.5)**2)**.5
        yield part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height], '#%02X%02X%02X%02X'%color,
                   **({'singleSided':True} if color[3]<255 else {}))


def models():
    source=Sources()
    for owner,(art,state,alternate) in BOTTLES.items():
        poses = {key: dict(frames=[dict(parts=list(geometry(source.frame(art,key),owner)))],
                           delays=[1]) for key in (state,alternate)}
        parts = poses[state]['frames'][0]['parts']
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState=state,sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates=poses,
                   description='See SOURCES_MAP_SMALLBOTTLES.md for the source item.')


def author(check):
    export_batch(MODEL,'author_map_smallbottles.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
