"""Miniature display figurines."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_figurines.yml'
PREFIX = 'CMU3DMapFigurines'
OWNERS = {
    'ToyDeathRipley': ('Objects/Fun/mech_figurines.rsi', ('deathripley',)),
    'ToyFireRipley': ('Objects/Fun/mech_figurines.rsi', ('fireripley',)),
    'ToyHonk': ('Objects/Fun/mech_figurines.rsi', ('honk',)),
    'ToyMauler': ('Objects/Fun/mech_figurines.rsi', ('mauler',)),
    'ToyOdysseus': ('Objects/Fun/mech_figurines.rsi', ('odysseus',)),
    'ToyRipley': ('Objects/Fun/mech_figurines.rsi', ('ripley',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    loader = state.endswith('ripley')
    bottom = 25 if loader else 24
    shoulder = 11 if state in ('honk','mauler') else 10
    foot = bottom - 4
    return np.select([y==bottom-1, y==bottom-2, y>=foot, y>=17, y<shoulder,
                      (x<12)|(x>19), (y<14)&(x>=14)&(x<18)], [1,2,3,4,5,6,7],8), [
        ('Plinth',-.125,.0625),('Raised plinth',-.109375,.046875),('Feet',-.09375,.03125),
        ('Legs',-.0625,.03125),('Head trim',-.0625,.015625),('Outer limbs',-.078125,.03125),
        ('Visor',-.109375,.046875),('Cabin',-.09375,.046875)]


def geometry(pool, owner, state, frame, image):
    field, levels = sections(owner,state)
    bottom = image.getbbox()[3]
    alpha = np.asarray(image)[:,:,3].astype(int)
    image.putalpha(255)
    parts = []
    for i,(rect,code) in enumerate(rectangles(np.where(alpha,field*256+alpha,0))):
        index,opacity = divmod(code,256)
        label,low,high = levels[index-1]
        l,t,r,b = rect
        surface = pool.crop(owner+state.replace('-','').replace('_','')+'F'+str(frame)+'P'+str(i),image,rect)
        parts.append(part(label,[(l-16)/32,low,(bottom-b)/32],[(r-16)/32,high,(bottom-t)/32],
                          '#FFFFFF' if opacity==255 else f'#FFFFFF{opacity:02X}',
                          surface=surface,surfaceAxis='XZ',**({'singleSided':True} if opacity<255 else {})))
    return parts


def author(check):
    pool = FixtureSurfaces('Figurines',36864,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_FIGURINES.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_figurines.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
