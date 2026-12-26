"""Dropped medical gas cylinder in its intact appearance."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_anesthetic.yml'
PREFIX = 'CMU3DMapAnesthetic'
OWNERS = {'CMAnestheticTankFilled': ('_RMC14/Objects/Tanks/anesthetic.rsi', ('icon',))}


def sections(owner, state):
    # Follow the diagonal axis in the stock dropped art. Paired diagonal
    # pixel runs rise to the crest of the round body.
    y,x = np.indices((32,32))
    along, across = x+y, np.abs(x-y+1)
    return np.select([along<=17, along<=20, along<=22, along>=46,
                      along>=44, across>=4, across==3, across==2, across==1],
                     [1,2,3,4,5,6,7,8,9],10), [
        ('Top fitting',.052,.111), ('Collar',.035,.136), ('Neck',.045,.125),
        ('Foot',.039,.135), ('Base ring',.011,.163), ('Outer curve',.055,.119),
        ('Lower curve',.026,.148), ('Side curve',.011,.163),
        ('Shoulder',.003,.171), ('Crown',0,.174)]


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
    pool = FixtureSurfaces('Anesthetic',36864,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_ANESTHETIC.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_anesthetic.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
