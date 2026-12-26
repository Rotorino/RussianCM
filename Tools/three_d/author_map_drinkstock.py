"""Curved glass bottles, tea and six independently counted canned drink poses."""
import argparse
from math import sqrt

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_drinkstock.yml'
ROOT = '_RMC14/Objects/Consumable/Drinks/'
PACK = 'RMCBeerPack'
OWNERS = {
    'RMCBeerPack': ('beer_pack.rsi', '6-pack-6'),
    'RMCDrinkAlcoholAbsinthe': ('absinthe.rsi', 'icon'),
    'RMCDrinkAlcoholCognac': ('cognac.rsi', 'icon'),
    'RMCDrinkAlcoholDavenport': ('davenport.rsi', 'icon'),
    'RMCDrinkAlcoholGin': ('gin.rsi', 'icon'),
    'RMCDrinkAlcoholGoldschlager': ('goldschlager.rsi', 'icon'),
    'RMCDrinkAlcoholPurpleWine': ('purple_wine.rsi', 'icon'),
    'RMCDrinkAlcoholRum': ('rum.rsi', 'icon'),
    'RMCDrinkAlcoholVermouth': ('vermouth.rsi', 'icon'),
    'RMCDrinkAlcoholVodkaChessBlackBishop': ('black_bishop_vodka.rsi', 'icon'),
    'RMCDrinkAlcoholVodkaChessBlackKnight': ('black_knight_vodka.rsi', 'icon'),
    'RMCDrinkAlcoholVodkaChessBlackQueen': ('black_queen_vodka.rsi', 'icon'),
    'RMCDrinkAlcoholVodkaChessBlackRook': ('black_rook_vodka.rsi', 'icon'),
    'RMCDrinkTea': ('tea.rsi', 'base'),
    'RMCDrinkTeaSPP': ('tea.rsi', 'tea_spp'),
}


def vessel(pool, image, owner, count):
    left, top, right, bottom = image.getbbox()
    alpha = np.array(image)[:,:,3]
    rgb = image.copy()
    rgb.putalpha(255)
    parts = []
    for x in range(left,right):
        def section(y):
            if not alpha[y,x]:
                return None
            if count:
                # Columns belong to three paired cans. The stock view
                # exposes the tops of the back row above the front row.
                pair = min(2,(x-3)//8)
                radius = sqrt(max(.25,16-(x-7-8*pair)**2))/32
                front = (1,4,6)[pair] <= count
                back = (2,3,5)[pair] <= count
                if not front and not back:
                    return -.02,.02,'Carrier'
                if front and y>=8:
                    return -.13-radius,-.13+radius,'Front can'
                if back:
                    return .13-radius,.13+radius,'Back can'
                return -.1,.1,'Carrier'
            cols = np.flatnonzero(alpha[y])
            half = (cols[-1]+1-cols[0])/2
            offset = x+.5-cols[0]-half
            radius = sqrt(half**2-offset**2)/32
            return -radius,radius,'Bottle'

        y = top
        while y<bottom:
            band = section(y)
            end = y+1
            while end<bottom and alpha[end,x]==alpha[y,x] and section(end)==band:
                end+=1
            if band:
                near,far,label = band
                opacity = int(alpha[y,x])
                face = pool.crop(f'{owner}N{count}X{x}Y{y}',rgb,(x,y,x+1,end))
                parts.append(part(label,[(x-16)/32,near,(bottom-end)/32],[(x-15)/32,far,(bottom-y)/32],
                                  f'#FFFFFF{opacity:02X}',surface=face,surfaceAxis='XZ',
                                  **({'singleSided':True} if opacity<255 else {})))
                if label=='Front can' and back_row(count,x):
                    # Complete the rear cylinder below the visible shoulder.
                    parts.append(part('Rear body',[(x-16)/32,near+.26,(bottom-end)/32],
                                      [(x-15)/32,far+.26,(bottom-y)/32],'#664933'))
            y=end
    return parts


def back_row(count,x):
    return (2,3,5)[min(2,(x-3)//8)]<=count


def author(check):
    pool = FixtureSurfaces('DrinkStock',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(sheet,default) in OWNERS.items():
        rsi = ROOT+sheet
        states = {}
        image = Image.new('RGBA',(32,32))
        for count in (range(1,7) if owner==PACK else (0,)):
            state = f'6-pack-{count}' if count else default
            image.alpha_composite(src.frame(rsi,state))
            parts = vessel(pool,image,owner,count)
            states[state] = dict(frames=[dict(parts=parts)],delays=[1])
        entries.append(dict(type='cmu3DModel',id='CMU3DMapDrinkStock'+owner,label=owner,status='draft',
                            sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=rsi,
                            referenceState=default,sourceDirections=1,sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                            parts=states[default]['frames'][0]['parts'],spriteStates=states,
                            description='See SOURCES_MAP_DRINKSTOCK.md.'))
    pool.finish()
    export_batch(MODEL,'author_map_drinkstock.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
