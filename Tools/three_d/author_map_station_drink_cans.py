"""Beer and grape drink cans with the original sealed and open prints."""
import argparse

import numpy as np

import build_models as bm
from math import sqrt
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_station_drink_cans.yml'
PREFIX = 'CMU3DMapDrinkCan'
OWNERS = {
    'DrinkBeerCan': ('Objects/Consumable/Drinks/beer_can.rsi', ('icon', 'icon_open')),
    'DrinkGrapeCan': ('Objects/Consumable/Drinks/purple_can.rsi', ('icon', 'icon_open')),
}


def geometry(pool, owner, state, frame, image):
    # A separate column per source pixel keeps the print square on the
    # rounded body. Each end narrows to a rolled rim.
    bottom = 24 if owner=='DrinkBeerCan' else 25
    alpha = np.asarray(image)[:,:,3].copy()
    image.putalpha(255)
    parts = []
    for x in range(11,20):
        # The grape can has an eight-pixel inferred depth between the
        # front and rear shelf posts. The nine-pixel label stays intact.
        radius = sqrt(4.5**2-(x-15)**2)/32
        if owner=='DrinkGrapeCan':
            radius *= 8/9
        start = bottom-16
        while start<bottom:
            opacity = int(alpha[start,x])
            end = start+1
            while end<bottom and int(alpha[end,x])==opacity and end not in (bottom-15,bottom-14,bottom-1):
                end+=1
            if opacity:
                cap = start<bottom-14
                foot = start==bottom-1
                depth = radius*(.74 if start==bottom-16 else .91 if cap or foot else 1)
                rect = (x,start,x+1,end)
                surface = pool.crop(owner+state.replace('_','')+f'X{x}Y{start}',image,rect)
                label = 'Pull tab and lid' if cap else 'Foot ring' if foot else 'Printed body'
                parts.append(part(label,[(x-16)/32,-depth,(bottom-end)/32],
                                  [(x-15)/32,depth,(bottom-start)/32],f'#FFFFFF{opacity:02X}',
                                  surface=surface,surfaceAxis='XZ',**({'singleSided':True} if opacity<255 else {})))
            start=end
    return parts


def author(check):
    pool = FixtureSurfaces('DrinkCan',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in states:
            src.frame(rsi,state)
            delays = next(s for s in src.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            frames = [dict(parts=geometry(pool,owner,state,i,src.frame(rsi,state,frame=i))) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=[owner],
            referencePrototype=owner,referenceRsi=rsi,referenceState=states[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_DRINK_CANS.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_station_drink_cans.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
