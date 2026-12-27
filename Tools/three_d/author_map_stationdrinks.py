"""Countertop containers with independent closures, liquid levels and glass highlights."""
import argparse
from math import sqrt
from pathlib import Path

import numpy as np

import build_models as bm
import solution_glass_states as sg
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_stationdrinks.yml'
PREFIX = 'CMU3DMapStationDrink'
OWNERS = {
    'DrinkAbsintheBottleFull': 'absinthebottle',
    'DrinkBlueHawaiianGlass': 'glass_clear',
    'DrinkCartonOrange': 'orangejuice',
    'DrinkCoffeeJug': 'generic_jug',
    'DrinkColaCan': 'cola',
    'DrinkDetFlask': 'detflask',
    'DrinkFlaskBar': 'barflask',
    'DrinkFourteenLokoCan': 'fourteen_loko',
    'DrinkGlassCoupeShaped': 'glass_coupe_shape',
    'DrinkGoldenCup': 'golden_cup',
    'DrinkJar': 'jar',
    'DrinkJuiceOrangeCarton': 'orangejuice',
    'DrinkMilkCarton': 'milk',
    'DrinkPoisonWinebottleFull': 'pwinebottle',
    'DrinkRootBeerFloatGlass': 'glass_clear',
    'DrinkRumBottleFull': 'rumbottle',
    'DrinkShaker': 'shaker',
    'DrinkTeacup': 'teacup',
    'DrinkTequilaBottleFull': 'tequillabottle',
    'DrinkVacuumFlask': 'vacuumflask',
    'DrinkWaterBottleFull': 'waterbottle',
    'DrinkWaterJug': 'glass_clear',
    'DrinkWineGlass': 'glass_clear',
}

# Default stock solutions after MapInit. The full visual catalog remains
# available for subsequent fill changes. Uncatalogued mixtures stay native.
# Values are vessel override, displayed level and source layer tint.
SOLUTIONS = {
    'DrinkWaterBottleFull': (None,5,'#0064C8'),
    'DrinkAbsintheBottleFull': (None,5,'#33EE00'),
    'DrinkRumBottleFull': (None,5,'#F09F42'),
    'DrinkTequilaBottleFull': (None,5,'#D7D1D155'),
    'DrinkWaterJug': (None,5,'#0064C8'),
    'DrinkWineGlass': ('wineglass',3,'#7E4043'),
    'DrinkBlueHawaiianGlass': ('bluehawaiian',2,'#FFFFFF'),
    'DrinkRootBeerFloatGlass': ('rootbeerfloatglass',4,'#FFFFFF'),
    'DrinkTeacup': (None,4,'#8A5A3A'),
    'DrinkGlassCoupeShaped': (None,0,'#FFFFFF'),
    'DrinkJar': (None,0,'#FFFFFF'),
}
SPECIAL = {'wineglass':5,'bluehawaiian':4,'rootbeerfloatglass':7}


def catalog(stem):
    rsi = sg.DRINKS+stem+'.rsi'
    if stem in SPECIAL:
        bases, count = ['icon_empty'], SPECIAL[stem]
    elif rsi in sg.FILL_LEVELS:
        bases = ['icon_empty','icon_open'] if rsi in sg.BOTTLES else ['icon']
        count = sg.FILL_LEVELS[rsi]
    else:
        bases = ['icon'] if stem in ('shaker','golden_cup') else ['icon','icon_open']
        count = 0
    return (rsi, [('Base',state) for state in bases]+
            [('Fill',f'fill-{i}') for i in range(1,count+1)]+
            ([('Overlay','icon-front')] if rsi in sg.OVERLAID else []))


def strips(pool, src, stem):
    rsi, states = catalog(stem)
    images = {state:src.frame(rsi,state).copy() for _,state in states}
    mask = np.logical_or.reduce([np.asarray(im)[:,:,3]>0 for im in images.values()])
    bottom = int(np.flatnonzero(mask.any(axis=1))[-1])+1
    parts = []
    for role,state in states:
        image = images[state]
        alpha = np.asarray(image)[:,:,3].copy()
        image.putalpha(255)
        result = []
        for x in np.flatnonzero(alpha.any(axis=0)).tolist():
            def section(y):
                if not alpha[y,x]:
                    return None
                cols = np.flatnonzero(mask[y])
                width = (cols[-1]+1-cols[0])/2
                dx = x+.5-cols[0]-width
                # Cartons have folded flat panels. Glass and metal vessels
                # follow the row silhouette with a circular section.
                if stem=='golden_cup':
                    # Handles arc outside the rolled lip. Use separate
                    # radial sections for the bowl, stem and flared foot.
                    half = 9 if y<=8 else 7 if y<=15 else 6 if y==16 else 4 if y<=18 else 3 if y<=24 else 6
                    delta = abs(x-15.5)
                    if y<5 or delta>=half:
                        return int(alpha[y,x]),1/32
                    depth = sqrt(half**2-delta**2)/32
                elif stem in ('milk','orangejuice'):
                    depth = min(width,6)/32
                else:
                    depth = sqrt(width*width-dx*dx)/32
                    if stem in ('barflask','detflask'):
                        depth *= .48
                return int(alpha[y,x]),depth
            y = 0
            while y<bottom:
                band = section(y)
                end = y+1
                while end<bottom and section(end)==band:
                    end += 1
                if band:
                    opacity,depth = band
                    label = stem.replace('_','')+state.replace('_','').replace('-','')+f'X{x}Y{y}'
                    face = pool.crop(label,image,(x,y,x+1,end))
                    front = -depth-{'Base':0,'Fill':.003,'Overlay':.006}[role]
                    back = depth if role=='Base' else front+.001
                    result.append(part(role,[(x-16)/32,front,(bottom-end)/32],[(x-15)/32,back,(bottom-y)/32],
                                       f'#FFFFFF{opacity:02X}',surface=face,surfaceAxis='XZ',
                                       **({'singleSided':True} if opacity<255 else {})))
                y = end
        parts.append(dict(role=role,rsi=rsi,state=state,parts=result))
    return parts


def author(check):
    src = Sources()
    pool = FixtureSurfaces('StationDrinks',36864,53247,check,reuse_crops=True)
    entries = []
    sheets = {stem:strips(pool,src,stem) for stem in sorted(set(OWNERS.values())|SPECIAL.keys())}
    for owner,stem in OWNERS.items():
        layers = list(sheets[stem])
        rsi = layers[0]['rsi']
        state = layers[0]['state']
        model = dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=[owner],
                     referencePrototype=owner,referenceRsi=rsi,referenceState=state,sourceDirections=1,
                     useEntityRotation=True,placement='surface',description='See SOURCES_MAP_STATIONDRINKS.md.')
        if owner in SOLUTIONS:
            alternate, level, tint = SOLUTIONS[owner]
            if alternate:
                layers.extend(sheets[alternate])
            base = sheets[alternate or stem][0]
            pose = [sg.pose('Base',base['rsi'],base['state']),
                    sg.pose('Fill',base['rsi'],'fill-'+str(level or 1),level>0,tint)]
            if rsi in sg.OVERLAID:
                pose.append(sg.pose('Overlay',rsi,'icon-front',not alternate))
            model['solutionAppearance'] = dict(layers=layers,defaultLayers=pose)
            model['parts'] = sg.compose_parts(model)
            sg.portable_states(model)
        else:
            model.update(sourceSpriteOffset='0,0',sourceSpriteRotates=True,parts=layers[0]['parts'],
                         spriteStates={g['state']:dict(frames=[dict(parts=g['parts'])],delays=[1]) for g in layers})
        entries.append(model)
    pool.finish()
    export_batch(MODEL,'author_map_stationdrinks.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
