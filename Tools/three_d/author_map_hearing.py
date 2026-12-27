"""Dropped earmuffs, radio headsets and music headphones."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_hearing.yml'
PREFIX = 'CMU3DMapHearing'
OWNERS = {
    'RMCEarmuffs': ('_RMC14/Objects/Clothing/Ears/earmuffs.rsi', ('icon',)),
    'CMHeadset': ('_RMC14/Objects/Clothing/headsets.rsi', ('generic_headset',)),
    'RMCHeadsetDistressWeYa': ('_RMC14/Objects/Clothing/headsets.rsi', ('we_ya_headset',)),
    'ClothingMultipleHeadphones': ('Clothing/Multiple/headphones.rsi', ('icon','icon-on')),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if owner=='RMCEarmuffs':
        return np.select([y<14,y<17,(x<11)|(x>19), (x==14)|(x==16)], [1,2,3,4],5), [
            ('Headband',.024,.065),('Adjusters',.029,.058),('Cup shells',0,.13),
            ('Cushion rim',.012,.115),('Ear pads',.004,.123)]
    if owner=='ClothingMultipleHeadphones':
        return np.select([y<12,y<14,(x<9)|(x>22)], [1,2,3],4), [
            ('Padded band',.018,.052),('Yokes',.02,.045),('Outer cups',0,.083),('Cushions',.004,.092)]
    radius = (x-17)**2+(y-14)**2
    return np.select([y<7,y<10,(x<12)&(y>19),y>=19,radius<=5,radius<=12], [1,2,3,4,5,6],7), [
        ('Ear hook',.011,.042),('Upper arm',.016,.035),('Microphone',0,.039),
        ('Boom',.009,.029),('Center badge',0,.116),('Earpiece shell',0,.105),('Rim',.004,.087)]


def geometry(pool, owner, state, frame, image):
    field, levels = sections(owner,state)
    alpha = np.asarray(image)[:,:,3].astype(int)
    if state == 'icon-on':
        # The powered sprite adds floating music notes to the unchanged cups.
        base = np.asarray(Sources().frame(OWNERS[owner][0], 'icon'))
        body = base[:,:,3] > 0
        if not np.array_equal(np.asarray(image)[body], base[body]):
            raise ValueError('Powered headphones changed their physical silhouette')
        levels.append(('Music notes',.158,.16))
        field = np.where(body, field, len(levels))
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
    pool = FixtureSurfaces('Hearing',36864,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_HEARING.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_hearing.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
