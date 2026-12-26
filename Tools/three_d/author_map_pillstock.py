"""Loose tablets and capsules."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_pillstock.yml'
PREFIX = 'CMU3DMapPillStock'
OWNERS = {
    'AU14PillSpeedDemon': ('_RMC14/Objects/Chemistry/pills.rsi', ('pill2', 'pill1')),
    'CMPillDexalin': ('_RMC14/Objects/Chemistry/pills.rsi', ('pill16', 'pill1')),
    'CMPillTricordrazine': ('_RMC14/Objects/Chemistry/pills.rsi', ('pill5', 'pill1')),
    'PillSpaceDrugs': ('Objects/Specific/Chemistry/pills.rsi', ('pill', 'pill1')),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if state == 'pill16':
        r = (x-15)**2 + (y-17)**2
        return np.select([r>=10,x==15,r>=6],[1,2,3],4), [
            ('Round bevel',.009,.042),('Score',0,.046),('Shoulder',.003,.051),('Crown',0,.056)]
    r = np.maximum(abs(x-15)-3,0)**2 + (y-17)**2
    return np.select([r>=5,r>=4,x==15,r>=1],[1,2,3,4],5), [
        ('End bevel',.026,.059),('Shell edge',.016,.071),('Seam',.002,.084),
        ('Shell curve',.005,.082),('Shell crown',0,.087)]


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
    pool = FixtureSurfaces('PillStock',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    # Allocate the authored crops first so shared network-state pixels keep their original slots.
    appearances = {owner: {} for owner in OWNERS}
    for index in (0, 1):
        for owner,(rsi,states) in OWNERS.items():
            state = states[index]
            src.frame(rsi,state)
            delays = next(s for s in src.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            frames = [dict(parts=geometry(pool,owner,state,i,src.frame(rsi,state,frame=i).copy())) for i in range(len(delays))]
            appearances[owner][state] = dict(frames=frames,delays=delays)
    for owner,(rsi,states) in OWNERS.items():
        poses = appearances[owner]
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=[owner],
            referencePrototype=owner,referenceRsi=rsi,referenceState=states[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_PILLSTOCK.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_pillstock.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
