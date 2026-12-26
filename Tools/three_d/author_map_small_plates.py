"""Small service plates and the discarded plastic dish."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_small_plates.yml'
PREFIX = 'CMU3DMapPlate'
OWNERS = {
    'FoodPlateSmall': ('Objects/Consumable/Food/plates.rsi', ('plate-small',)),
    'FoodPlateSmallPlastic': ('Objects/Consumable/Food/plates.rsi', ('plate-small-plastic',)),
    'FoodPlateSmallTrash': ('Objects/Consumable/Food/plates.rsi', ('plate-small-trash',)),
}


def sections(owner, state):
    # Printed rim, raised edge and recessed eating surface. Match the original
    # foreshortening, including the missing right edge of the discarded plate.
    y,x = np.indices((32,32))
    radial = ((x-16)/11.5)**2+((y-19)/4.5)**2
    h = .034 if owner=='FoodPlateSmall' else .026
    return np.select([radial>.77,radial>.51], [1,2],3), [
        ('Lip',h*.40,h), ('Sloped rim',h*.16,h*.82), ('Well',0,h*.55)]


def geometry(pool, owner, state, frame, image):
    field, levels = sections(owner,state)
    alpha = np.asarray(image)[:,:,3].astype(int)
    image.putalpha(255)
    parts = []
    for i,(rect,code) in enumerate(rectangles(np.where(alpha,field*256+alpha,0))):
        index,opacity = divmod(code,256)
        label,low,high = levels[index-1]
        l,t,r,b = rect
        surface = pool.crop(owner+state.replace('-','').replace('_','')+'F'+str(frame)+'P'+str(i),image,rect)
        parts.append(part(label,[(l-16)/32,(16-b)/32,low],[(r-16)/32,(16-t)/32,high],
                          '#FFFFFF' if opacity==255 else f'#FFFFFF{opacity:02X}',
                          surface=surface,surfaceAxis='XY',**({'singleSided':True} if opacity<255 else {})))
    return parts


def author(check):
    pool = FixtureSurfaces('Plate',36864,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_SMALL_PLATES.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_small_plates.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
