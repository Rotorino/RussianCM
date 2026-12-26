"""Dropped dressings, treatment supplies and a medical mask."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_dressings.yml'
PREFIX = 'CMU3DMapDressing'
OWNERS = {
    'CMBurnKit1': ('_RMC14/Objects/Medical/medical.rsi', ('burnkit',)),
    'CMGauze1': ('_RMC14/Objects/Medical/medical.rsi', ('gauze',)),
    'CMGauze10': ('_RMC14/Objects/Medical/medical.rsi', ('gauze',)),
    'CMMaskGasMedical': ('_RMC14/Objects/Clothing/Mask/medical.rsi', ('icon',)),
    'CMOintment1': ('_RMC14/Objects/Medical/medical.rsi', ('ointment',)),
    'CMSurgicalLine': ('_RMC14/Objects/Medical/medical.rsi', ('line_brute',)),
    'CMSynthGraft': ('_RMC14/Objects/Medical/medical.rsi', ('line_burn',)),
    'CMTraumaKit1': ('_RMC14/Objects/Medical/medical.rsi', ('traumakit',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if state in ('burnkit','traumakit'):
        return np.select([y>=22,y==21,(x<=10)|(x>=22),y>=19,y==16],[1,2,3,4,5],6), [
            ('Lower flap',0,.055),('Fastener',0,.091),('Stitched edge',0,.076),
            ('Fold',0,.081),('Lid seam',0,.094),('Padded face',0,.108)]
    if state=='gauze':
        # The roll runs diagonally from its wound end to the upper right.
        ridge = np.abs(x+y-34)
        return np.select([(x>=17)&(y>=20),x-y<=-7,ridge>=4,ridge>=2],[1,2,3,4],5), [
            ('Unrolled tail',0,.016),('Wound end',0,.105),('Selvedge',.025,.105),
            ('Roll shoulder',.007,.133),('Wrap',0,.15)]
    if state=='icon':
        return np.select([(y>=21)|(y<14),(x<13)|(x>=19),(x==15)|(x==16)],[1,2,3],4), [
            ('Elastic',0,.024),('Fold',0,.048),('Nose ridge',0,.102),('Filter',0,.078)]
    if state=='ointment':
        return np.select([y<10,y<12,y>=22,(x<13)|(x>18)],[1,2,3,4],5), [
            ('Cap',0,.088),('Shoulder',0,.096),('Crimp',0,.024),
            ('Tube edge',0,.064),('Tube',0,.105)]
    if state=='line_brute':
        return np.select([y>=21,(x<13)|(x>=20),y<14,y>=19],[1,2,3,4],5), [
            ('Thread',0,.011),('Spool flange',0,.113),('Upper edge',0,.066),
            ('Lower edge',0,.063),('Winding',0,.094)]
    return np.select([y<12,y>=20,(x<=12)|(x>=20),y%2==0],[1,2,3,4],5), [
        ('Lever',0,.069),('End cap',0,.061),('Housing',0,.073),
        ('Grip ridges',0,.101),('Grip',0,.096)]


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
    pool = FixtureSurfaces('Dressing',49798,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_DRESSINGS.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_dressings.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
