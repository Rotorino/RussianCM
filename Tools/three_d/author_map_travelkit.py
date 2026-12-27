# CMU14 - saved fixture artwork and contact validation.
"""Dropped items with their original static artwork."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_travelkit.yml'
PREFIX = 'CMU3DMapTravelKit'
CLOTHING = {
    'BarberScissors': ('Objects/Tools/scissors.rsi', 'icon'),
    'BikeHorn': ('Objects/Fun/bikehorn.rsi', 'icon'),
    'CMFortuneCookie': ('_RMC14/Objects/Consumable/Food/fortune_cookie.rsi', 'base'),
    'ParcelWrap': ('Objects/Misc/ParcelWrap/parcel_wrap.rsi', 'brown'),
    'RMCMegaphone': ('_RMC14/Objects/Tools/megaphone.rsi', 'megaphone'),
    'ToyFigurineClown': ('Objects/Fun/figurines.rsi', 'clown'),
    'TravelCamera': ('Objects/Devices/travel_camera.rsi', 'icon'),
}


def geometry(image, owner):
    x0,y0,x1,y1 = image.getbbox()
    for l,t,r,b,color in runs(image):
        u = (l+r-2*x0)/(2*(x1-x0))
        v = (t+b-2*y0)/(2*(y1-y0))
        edge = abs(u-.5) > .32
        if owner == 'TravelCamera':
            label, height = ('Strap',.022) if l>=22 else ('Lens',.148) if 11<=l<=16 and 13<=t<=18 else ('Body',.109)
        elif owner == 'ParcelWrap':
            label, height = ('Edge',.064) if abs(v+.6*u-.8)>.22 else ('Roll',.111)
        elif owner == 'RMCMegaphone':
            label, height = ('Grip',.054) if v>.62 and u>.6 else ('Horn',round(.161-.16*u,6)) if u<.47 else ('Motor',.087)
        elif owner == 'BikeHorn':
            label, height = ('Tube',.037) if abs(u-.5)<.15 else ('Bulb',.112) if v>.4 else ('Bell',.081)
        elif owner == 'ToyFigurineClown':
            label, height = ('Hair',.108) if edge else ('Face',.136) if v<.5 else ('Suit',.095)
        elif owner == 'CMFortuneCookie':
            label, height = ('Rim',.04) if edge else ('Fold',.081)
        else:
            label, height = ('Pivot',.032) if abs(u-.5)<.08 else ('Steel',.015)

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
                   description='See SOURCES_MAP_TRAVELKIT.md for the source item.')


def author(check):
    export_batch(MODEL,'author_map_travelkit.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
