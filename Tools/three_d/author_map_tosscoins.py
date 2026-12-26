# CMU14 - saved fixture artwork and contact validation.
"""Two-sided coin reliefs from the original toss and treasure sprites."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_tosscoins.yml'
PREFIX = 'CMU3DMapTravelKit'
COINS = {
    'TreasureCoinDiamond': ('Objects/Misc/coins.rsi', 'coinDiamond_1'),
    'TreasureCoinIron': ('Objects/Misc/coins.rsi', 'coinIron_1'),
    'd2Dice': ('Objects/Misc/coins.rsi', 'd2_1'),
}


def geometry(image):
    x0,y0,x1,y1 = image.getbbox()
    for l,t,r,b,color in runs(image):
        u = (l+r-2*x0)/(2*(x1-x0))
        v = (t+b-2*y0)/(2*(y1-y0))
        radial = ((u-.5)**2 + (v-.5)**2)**.5
        if radial > .4:
            label, height = 'Rim', .031
        elif radial < .27:
            label, height = 'Stamp', .029
        else:
            label, height = 'Field', .024

        yield part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height], '#%02X%02X%02X%02X'%color,
                   **({'singleSided':True} if color[3]<255 else {}))


def models():
    source=Sources()
    for owner,(art,state) in COINS.items():
        poses = {}
        for face in (1, 2):
            name = state[:-1] + str(face)
            relief = list(geometry(source.frame(art, name)))
            poses[name] = dict(frames=[dict(parts=relief)], delays=[1])
        parts = poses[state]['frames'][0]['parts']
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState=state,sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates=poses,
                   description='See SOURCES_MAP_TOSSCOINS.md for the source item.')


def author(check):
    export_batch(MODEL,'author_map_tosscoins.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
