"""Dropped clan garments and display pieces."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_clanwear.yml'
PREFIX = 'CMU3DMapClanWear'
OWNERS = {
    'CMUYautjaCapePoncho': ('CMU14/Yautja/cape_poncho.rsi', ('icon',)),
    'CMUYautjaClanGreaves2': ('CMU14/Yautja/greaves_clan_2.rsi', ('icon',)),
    'CMUYautjaHeavyClanArmor': ('CMU14/Yautja/armor_heavy_clan.rsi', ('icon',)),
    'CMUYautjaMask': ('CMU14/Yautja/mask.rsi', ('icon',)),
    'CMUYautjaMaskPred01Ebony': ('CMU14/Yautja/masks/pred_mask1_ebony.rsi', ('icon',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    side = abs(x-15)
    if owner == 'CMUYautjaCapePoncho':
        return np.select([y<11,side>=5,y>19,(x==12)|(x==15)|(x==18)],[1,2,3,4],5), [
            ('Neck fold',0,.06),('Shoulder fold',0,.043),('Pointed hem',0,.022),
            ('Raised pleats',0,.046),('Draped cloth',0,.031)]
    if owner == 'CMUYautjaHeavyClanArmor':
        return np.select([y<=10,side>=5,y>=17,(y==13)|(y==15),side<=1],[1,2,3,4,5],6), [
            ('Shoulder cap',0,.118),('Outer shell',0,.087),('Waist panels',0,.058),
            ('Horizontal ridges',0,.137),('Center ridge',0,.13),('Chest plate',0,.114)]
    if owner == 'CMUYautjaClanGreaves2':
        return np.select([y>=27,y<=19,side>=5,y>22,side<=1],[1,2,3,4,5],6), [
            ('Foot guards',0,.051),('Upper band',0,.08),('Side straps',0,.044),
            ('Shin plates',0,.067),('Center plate',0,.092),('Knee guards',0,.084)]
    if owner.startswith('CMUYautjaMask'):
        return np.select([side>=4,y<=11,(y==14)&(side>0),y>=18,side==0],[1,2,3,4,5],6), [
            ('Temple pieces',0,.041),('Brow',0,.081),('Eye recesses',0,.065),
            ('Jaw',0,.078),('Nasal ridge',0,.119),('Cheeks',0,.099)]
    raise ValueError(owner)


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
    pool = FixtureSurfaces('ClanWear',36864,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_CLANWEAR.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_clanwear.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
