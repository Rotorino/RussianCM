"""Dropped refuse sacks with four storage fill levels."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_trashbag.yml'
PREFIX = 'CMU3DMapRefuseSack'
OWNERS = {
    'TrashBag': ('Objects/Specific/Janitorial/trashbag.rsi', ('icon-0','icon-1','icon-2','icon-3')),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    level = int(state[-1])
    # The empty bag lies folded. As it fills, the rounded body widens and
    # deepens around the same gathered neck and tie.
    radius = 3.5 + 2*level
    q = ((x-16.5)/radius)**2 + ((y-19.5)/8.5)**2
    height = (.056,.14,.225,.32)[level]
    return np.select([y<9,y<11,y<13,q<.18,q<.48,q<.78,q<1],range(1,8),8), [
        ('Loose ends',.008,.037), ('Tie',.005,.052), ('Gathered neck',.006,.045),
        ('Crown',0,height), ('Central folds',0,height*.92), ('Shoulders',0,height*.79),
        ('Edge folds',.002,height*.61), ('Hem',.004,height*.4)]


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
    pool = FixtureSurfaces('RefuseSack',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in states:
            src.frame(rsi,state)
            delays = next(s for s in src.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            frames = [dict(parts=geometry(pool,owner,state,i,src.frame(rsi,state,frame=i).copy())) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=[owner],
            referencePrototype=owner,referenceRsi=rsi,referenceState=states[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_TRASHBAG.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_trashbag.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
