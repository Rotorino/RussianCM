"""Curved beverage bottles with separate cap and liquid layers."""
import argparse
from math import sqrt

import numpy as np

import build_models as bm
import solution_glass_states as sg
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_bottled.yml'
RSI = 'Objects/Consumable/Drinks/beer.rsi'
OWNERS = ['DrinkBeerBottleFull', 'DrinkBottleBeer']


def strips(pool, src, state):
    image = src.frame(RSI, state)
    alpha = np.asarray(image)[:,:,3].copy()
    image.putalpha(255)
    liquid = state.startswith('fill-')
    result = []
    for x in range(12,20):
        def profile(y):
            cols = np.flatnonzero(alpha[y])
            if not len(cols) or not alpha[y,x]:
                return None
            half = (cols[-1]+1-cols[0])/2
            offset = x+.5-cols[0]-half
            depth = sqrt(half**2-offset**2)/32
            return int(alpha[y,x]), depth, 'Neck' if y < 13 else 'Foot' if y==28 else 'Body'
        start = 7
        while start < 29:
            band = profile(start)
            end = start+1
            while end<29 and profile(end)==band:
                end+=1
            if band:
                opacity, depth, label = band
                face = pool.crop(state.replace('_','').replace('-','')+f'X{x}Y{start}',image,(x,start,x+1,end))
                # Source fill sits in front of the base, following the body radius.
                if liquid:
                    depth = sqrt(16-(x-15.5)**2)/32+.003
                result.append(part('Liquid' if liquid else label, [(x-16)/32,-depth,(29-end)/32],
                                   [(x-15)/32,.001-depth if liquid else depth,(29-start)/32],
                                   f'#FFFFFF{opacity:02X}',surface=face,surfaceAxis='XZ',
                                   **({'singleSided':True} if opacity<255 else {})))
            start = end
    return result


def author(check):
    src = Sources()
    pool = FixtureSurfaces('Bottled', 36864, 53247, check, reuse_crops=True)
    layers = [dict(role='Fill' if state.startswith('fill-') else 'Base', rsi=RSI, state=state,
                   parts=strips(pool,src,state))
              for state in ['icon_empty','icon_open',*[f'fill-{i}' for i in range(1,6)]]]
    entries = []
    for owner in OWNERS:
        full = owner == 'DrinkBeerBottleFull'
        default = [sg.pose('Base', RSI, 'icon_empty'), sg.pose('Fill', RSI, 'fill-5', full,
                                                             '#E3E77B' if full else '#FFFFFF')]
        model = dict(type='cmu3DModel', id='CMU3DMapBottled'+owner, label=owner, status='draft',
                     sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=RSI, referenceState='icon_empty',
                     sourceDirections=1, useEntityRotation=True, placement='surface',
                     solutionAppearance=dict(layers=layers,defaultLayers=default),
                     description='See SOURCES_MAP_BOTTLED.md for the glass, closure and fill layers.')
        model['parts'] = sg.compose_parts(model)
        entries.append(model)
    pool.finish()
    export_batch(MODEL, 'author_map_bottled.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
