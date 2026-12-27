"""Dropped T-ray scanners with independent stock display timing."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_trayscanners.yml'
PREFIX = 'CMU3DMapTrayDevice'
OWNERS = {
    'CMTRayScanner': ('_RMC14/Objects/Tools/t-ray.rsi', ('tray-off','tray-on')),
    'trayScanner': ('Objects/Tools/t-ray.rsi', ('tray-off','tray-on')),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if owner == 'CMTRayScanner':
        return np.select([y<8, (x==8)|(x==20), y<11, y<18, y<20, y==21, y>=23],
                         range(1,8),8), [
            ('Probe',.02,.066), ('Edge rails',.006,.083), ('Bezel',0,.093),
            ('Inset display',0,.086), ('Lower bezel',0,.093), ('Key row',0,.103),
            ('End cap',.003,.076), ('Keypad',0,.088)]
    return np.select([y<9, y<12, (x<13)|(x>19), y==12, y<19, y==19, y<24],
                     range(1,8),8), [
        ('Probe tip',.026,.054), ('Probe collar',.016,.068), ('Frame',.006,.079),
        ('Top rim',0,.09), ('Display',0,.081), ('Bottom rim',0,.09),
        ('Controls',0,.096), ('End cap',.004,.076)]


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
    pool = FixtureSurfaces('TrayDevice',36864,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_TRAYSCANNERS.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_trayscanners.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
