"""Portable transceiver, black box and radar storage unit."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_objectivegear.yml'
PREFIX = 'CMU3DMapObjectiveGear'
OWNERS = {
    'AU14ObjectiveItemAtmosphericRadarStorageUnit': ('CMU14/Items/objectiveprops.rsi', ('objective3',)),
    'AU14ObjectiveItemBlackboxRecorder': ('CMU14/Items/objectiveprops.rsi', ('objective2',)),
    'AU14ObjectiveItemPortableRadioTransceiver': ('CMU14/Items/objectiveprops.rsi', ('objective1',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if state == 'objective1':
        return np.select([(x<12)|(x>20), (y>20)&(x==16), y>20, (y==12)|(y==14),
                          (x==12)|(x==20)|(y==10)|(y==20)], [1,2,3,4,5], 6), [
            ('Wire bail',.023,.049),('Tuning control',0,.123),('Indicator panel',0,.084),
            ('Grille bars',0,.116),('Housing rim',0,.109),('Speaker insert',0,.098)]
    if state == 'objective2':
        return np.select([x>=20, y>=24, y>=19, (y==14)|(y==16), x==15, (x==10)|(x==19)],
                         [1,2,3,4,5,6],7), [
            ('Trailing lead',0,.034),('Panel sill',0,.086),('Connector panel',0,.117),
            ('Silver retaining bands',0,.181),('Case seam',0,.15),
            ('Side rails',0,.163),('Recorder housing',0,.17)]
    return np.select([(y>=23)&(y<26)&(x==24), (y>=23)&(y<26)&(x>6)&(x<13), y>=22,
                      (y>=19)&((x==10)|(x==24)), y>=19, (x==20)|(x==22),
                      (x==6)|(x==28)|(y==10)|(y==18)], [1,2,3,4,5,6,7],8), [
        ('Selector knob',0,.147),('Socket bank',0,.131),('Front panel',0,.108),
        ('Latch blocks',0,.163),('Case lip',0,.15),('Retaining bars',0,.205),
        ('Lid rim',0,.191),('Recessed lid',0,.179)]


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
    pool = FixtureSurfaces('ObjectiveGear',36864,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_OBJECTIVEGEAR.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_objectivegear.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
