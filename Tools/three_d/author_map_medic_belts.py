"""Dropped medical belts with storage overlays and map camouflage."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_medic_belts.yml'
PREFIX = 'CMU3DMapMedicCarry'
ROOT = '_RMC14/Objects/Clothing/Belt/'
BAG = ['CMBeltMedicBag','CMBeltMedicBagFilled','RMCBeltMedicBagSPPFilled']
BELT = ['CMBeltMedical','CMBeltMedicalFilled']
STATES = ('icon','half','full')
OWNERS = {
    'Belt': (ROOT+'medical.rsi', STATES),
    'Bag': (ROOT+'medicbag/jungle-classic.rsi', STATES),
    'BagSnow': (ROOT+'medicbag/snow-urban.rsi', STATES),
    'BagDesert': (ROOT+'medicbag/desert.rsi', STATES),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if owner=='Belt':
        return np.select([(x<2)|(x>=30), (x>=14)&(x<19), (y<16)|(y>=24),
                          (x==2)|(x==13)|(x==19)|(x==29),y<19],[1,2,3,4,5],6), [
            ('Strap',0,.038), ('Buckle',0,.062), ('Hem',0,.128), ('Side',0,.135),
            ('Flap',0,.178 if state=='full' else .161), ('Pocket',0,.151)]
    return np.select([(x<6)|(x>=25),y>=23,(x==6)|(x==24),y<16,y<19],
                     [1,2,3,4,5],6), [
        ('Belt',0,.045), ('Loop',0,.052), ('Gusset',0,.147), ('Seam',0,.153),
        ('Flap',0,.195 if state=='full' else .177), ('Bag',0,.169)]


def composite(src, rsi, state):
    image = src.frame(rsi,'icon').copy()
    if state!='icon':
        image.alpha_composite(src.frame(rsi,state))
    return image


def geometry(pool, owner, state, frame, image):
    field, levels = sections(owner,state)
    alpha = np.asarray(image)[:,:,3].astype(int)
    image.putalpha(255)
    parts = []
    for i,(rect,code) in enumerate(rectangles(np.where(alpha,field*256+alpha,0))):
        index,opacity = divmod(code,256)
        label,low,high = levels[index-1]
        # Soft fabric compresses flat when laid down. The thickest
        # filled pouch is just under five source pixels deep.
        high *= .78
        l,t,r,b = rect
        surface = pool.crop(owner+state.replace('-','').replace('_','')+'F'+str(frame)+'P'+str(i),image,rect)
        parts.append(part(label,[(l-16)/32,(16-b)/32,low],[(r-16)/32,(16-t)/32,high],
                          '#FFFFFF' if opacity==255 else f'#FFFFFF{opacity:02X}',
                          surface=surface,surfaceAxis='XY',**({'singleSided':True} if opacity<255 else {})))
    return parts


def author(check):
    pool = FixtureSurfaces('MedicCarry',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in states:
            src.frame(rsi,state)
            delays = next(s for s in src.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            frames = [dict(parts=geometry(pool,owner,state,i,composite(src,rsi,state))) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        refs = BELT if owner=="Belt" else BAG if owner=="Bag" else []
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=refs,
            referencePrototype=(refs or BAG)[0],referenceRsi=rsi,referenceState=states[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_MEDIC_BELTS.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_medic_belts.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
