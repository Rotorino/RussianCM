# CMU14 - saved fixture artwork and contact validation.
"""Dropped items with their original static artwork."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_map_shipclinic import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_snackplates.yml'
PREFIX = 'CMU3DMapHeadwear'
CLOTHING = {
    'CMMREFoodChickenTender': ('_RMC14/Objects/Consumable/Food/mre_contents.rsi', 'chicken_tender'),
    'FoodBreadPlainSlice': ('Objects/Consumable/Food/Baked/bread.rsi', 'plain-slice'),
    'FoodMeatSausage': ('_RMC14/Objects/Consumable/Food/meat.rsi', 'sausage'),
    'FoodMeatSausageCooked': ('_RMC14/Objects/Consumable/Food/meat.rsi', 'sausage-cooked'),
    'FoodOrange': ('Objects/Specific/Hydroponics/orange.rsi', 'produce'),
}


def geometry(image, owner):
    if owner == 'FoodBreadPlainSlice':
        # Dark crust sits below the lighter crumb. Each upper rectangle
        # starts exactly where the supporting color ends.
        spans = rectangles(image)
        count = max(span[6] for span in spans)

        def level(index):
            return round(.052 + .016 * int(index) / count, 6) if index else 0

        for l,t,r,b,color,base,top in spans:
            label = 'Crust' if top <= count/2 else 'Crumb'
            yield part(f'{label} {l}.{t}.{top}', [(l-16)/32,(16-b)/32,level(base)],
                       [(r-16)/32,(16-t)/32,level(top)], '#%02X%02X%02X%02X'%color)
        return
    x0,y0,x1,y1 = image.getbbox()
    for l,t,r,b,color in runs(image):
        u = (l+r-2*x0)/(2*(x1-x0))
        v = (t+b-2*y0)/(2*(y1-y0))
        edge = abs(u-.5) > .32
        if owner.startswith('FoodMeatSausage'):
            label = 'Tied end' if abs(u-.5) > .4 else 'Casing'
            height = .036 + .146 * max(0, 1 - ((v-.5)*2)**2 - ((u-.5)*1.55)**4)**.5
        elif owner == 'FoodOrange':
            label = 'Peel' if v > .18 else 'Stem'
            height = .046 + .295 * max(0, 1 - ((u-.5)*1.9)**2 - ((v-.53)*1.9)**2)**.5
        else:
            label = 'Breading' if edge or abs(v-.5) > .3 else 'Crust'
            height = .035 + .083 * max(0, 1 - ((u-.5)*1.75)**2 - ((v-.5)*1.75)**2) + color[0]/18000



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
                   description='See SOURCES_MAP_SNACKPLATES.md for the source item.')


def author(check):
    export_batch(MODEL,'author_map_snackplates.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
