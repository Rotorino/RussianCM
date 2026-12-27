"""Dropped stacks of folded canvas sacks and filled bags."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_sacks.yml'
PREFIX = 'CMU3DMapSack'
OWNERS = {
    'CMSandbagEmpty': ('_RMC14/Objects/Misc/sandbags.rsi', ('sandbag_stack',)),
    'CMSandbagEmpty25': ('_RMC14/Objects/Misc/sandbags.rsi', ('sandbag_stack',)),
    'CMSandbagFull': ('_RMC14/Objects/Misc/sandbags.rsi', ('sandbag_pile',)),
    'CMSandbagFull25': ('_RMC14/Objects/Misc/sandbags.rsi', ('sandbag_pile',)),
    'CMSandbagFull50': ('_RMC14/Objects/Misc/sandbags.rsi', ('sandbag_pile',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if state=='sandbag_stack':
        return np.select([y>=22,y==21,y==20,y==19,y==18,(x==10)|(x==22),y<=12],
                         [1,2,3,4,5,6,7],8), [
            ('Bottom fold',0,.031),('Hem',0,.048),('Middle fold',0,.057),
            ('Rolled seam',0,.076),('Top fold',0,.086),('Edge seam',0,.092),
            ('Turned back',0,.112),('Folded canvas',0,.105)]
    # Lower sack extends to the right, upper sack sits diagonally across it.
    return np.select([y>=23,(x>=19)&(y>=21),(x>=19)&(y>=16),y>=21,
                      (x<=8)|(y<=13),y>=19],[1,2,3,4,5,6],7), [
        ('Lower ties',0,.045),('Sack edge',0,.081),('Lower fill',0,.105),
        ('Corner',0,.113),('Top seam',0,.141),('Shoulder',0,.166),('Top fill',0,.195)]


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
    pool = FixtureSurfaces('Sack',49798,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_SACKS.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_sacks.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
