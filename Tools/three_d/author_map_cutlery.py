"""Plastic spoon and fork."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_cutlery.yml'
PREFIX = 'CMU3DMapCutlery'
OWNERS = {
    'ForkPlastic': ('Objects/Misc/utensils.rsi', ('plastic_fork',)),
    'RMCSpoonPlastic': ('_RMC14/Objects/Tools/Kitchen/spoon.rsi', ('plastic',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if state == 'plastic_fork':
        return np.select([y<9,y<14,y<20,x==15],[1,2,3,4],5), [
            ('Tines',.012,.025),('Shoulder',.006,.026),('Neck',.003,.024),
            ('Handle spine',0,.031),('Grip edge',0,.023)]
    r = ((x-15)/3.5)**2 + ((y-8.5)/4)**2
    return np.select([(y<13)&(r<.24),(y<13)&(r<.61),y<13,y<19,x==15],[1,2,3,4,5],6), [
        ('Bowl floor',0,.011),('Curved bowl',.008,.029),('Lip',.025,.041),
        ('Neck',.013,.035),('Handle ridge',0,.032),('Grip edge',0,.025)]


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
    pool = FixtureSurfaces('Cutlery',36864,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_CUTLERY.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_cutlery.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
