# CMU14 - saved fixture artwork and contact validation.
"""Dropped items with their original static artwork."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_fieldmeals.yml'
PREFIX = 'CMU3DMapTravelKit'
CLOTHING = {
    'CMMREComponentChickenTender': ('_RMC14/Objects/Consumable/Food/mre_components.rsi', 'entree'),
    'CMMREComponentFlan': ('_RMC14/Objects/Consumable/Food/mre_components.rsi', 'dessert'),
    'CMMREComponentMashedPotatoes': ('_RMC14/Objects/Consumable/Food/mre_components.rsi', 'side'),
    'CMMREComponentPizzaSquare': ('_RMC14/Objects/Consumable/Food/mre_components.rsi', 'entree'),
    'CMMREComponentRiceOnigiri': ('_RMC14/Objects/Consumable/Food/mre_components.rsi', 'side'),
    'CMMREComponentSpaghettiChunks': ('_RMC14/Objects/Consumable/Food/mre_components.rsi', 'entree'),
    'CMMREComponentSugarCookie': ('_RMC14/Objects/Consumable/Food/mre_components.rsi', 'dessert'),
}


def geometry(image, owner):
    x0,y0,x1,y1 = image.getbbox()
    for l,t,r,b,color in runs(image):
        u = (l+r-2*x0)/(2*(x1-x0))
        v = (t+b-2*y0)/(2*(y1-y0))
        edge = abs(u-.5) > .32
        if v < .16 or v > .84:
            label, height = 'Seal', .024
        elif edge:
            label, height = 'Fold', .043
        else:
            label, height = 'Pouch', .074 if owner.endswith(('Flan','SugarCookie')) else .096

        yield part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height], '#%02X%02X%02X%02X'%color,
                   **({'singleSided':True} if color[3]<255 else {}))


def models():
    source=Sources()
    for owner,(art,state) in CLOTHING.items():
        parts=list(geometry(source.frame(art,state),owner))
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState=state,sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_FIELDMEALS.md for the source item.')


def author(check):
    export_batch(MODEL,'author_map_fieldmeals.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
