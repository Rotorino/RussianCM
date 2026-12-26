"""Loose visors, goggles, helmet covers and pens."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_visorspens.yml'
PREFIX = 'CMU3DMapVisorsPens'
OWNERS = {
    'AU14HelmetGarbRiotVisor': ('CMU14/Clothing/USCMHelmetGarb/riotvisor.rsi', ('icon',)),
    'PenCap': ('Objects/Misc/pens.rsi', ('pen_cap',)),
    'PenCentcom': ('Objects/Misc/pens.rsi', ('pen_centcom',)),
    'RMCHelmetGarbNightVision': ('_RMC14/Objects/Clothing/HelmetGarb/nv_goggles.rsi', ('icon',)),
    'RMCHelmetGarbNetting': ('_RMC14/Objects/Clothing/HelmetGarb/HelmetCovers/netting.rsi', ('icon',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if owner=='RMCHelmetGarbNetting':
        return np.select([y>22, y<13, (x<11)|(x>19), (x+y)%5==0], [1,2,3,4],5), [
            ('Loose ends',0,.008),('Folded edge',0,.022),('Hem',0,.018),
            ('Woven ridge',0,.035),('Netting',0,.029)]
    if owner=='AU14HelmetGarbRiotVisor':
        return np.select([y<10, y<13, y==13, abs(x-15)>=5, abs(x-15)>=3, y==21],
                         [1,2,3,4,5,6],7), [
            ('Hinge loops',.004,.018),('Side arms',0,.032),('Brow rail',0,.069),
            ('Side trim',0,.041),('Shield return',0,.054),
            ('Lower edge',.039,.061),('Curved shield',0,.074)]
    if owner=='RMCHelmetGarbNightVision':
        return np.select([y<11, y<14, y==14, y==21, (x==12)|(x==17), y>=19],
                         [1,2,3,4,5,6],7), [
            ('Helmet clip',.01,.036),('Hinge assembly',.004,.059),('Bridge',0,.086),
            ('Lens rims',.006,.079),('Tube crowns',0,.109),
            ('Focus rings',0,.098),('Eyepiece barrels',.004,.087)]
    return np.select([x-y < -4, x+y>=43, x+y>=40, x+y<30, x+y<33, x-y==-2],
                     [1,2,3,4,5,6],7), [
        ('Pocket clip',.023,.048),('Nib',.016,.027),('Tapered grip',.005,.033),
        ('Cap',0,.046),('Band',0,.043),('Barrel crown',0,.041),('Barrel',.003,.036)]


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
    pool = FixtureSurfaces('VisorsPens',36864,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_VISORSPENS.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_visorspens.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
