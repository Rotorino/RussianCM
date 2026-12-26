"""Loose rope coils, stabilizer packets and animated healing crystals."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_map_candles import tinted_wax
from author_map_hunterkit import sections
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection


MODEL = bm.WORLD_SOURCE / 'cmu_map_hunteraid.yml'
MEDICAL = 'CMU14/Yautja/medical.rsi'
ROPE = '_RMC14/Objects/Power/coil.rsi'
TAN = '#D2B48C'
OWNERS = {
    'CMUYautjaRope': (ROPE, ('coil3','coil2','coil1')),
    'CMUYautjaStabilizerGel': (MEDICAL, ('stabilizer_gel',)),
    'CMUYautjaAutoInjector': (MEDICAL, ('crystal','thwei_1')),
}


def profile(state, pixels):
    y,x = np.indices((32,32))
    if state.startswith('coil'):
        value = pixels[:,:,:3].astype(int).max(axis=2)
        h = int(state[-1])*.018
        return np.select([value < 48,value < 80,value < 112],[1,2,3],4), [
            ('Underside',.012+h),('Lower turn',.026+h),('Upper turn',.037+h),('Ridge',.046+h)]
    if state == 'stabilizer_gel':
        return np.select([y < 13,y >= 21,(x < 13)|(x >= 20)],[1,2,3],4), [
            ('Seal',.022),('Fold',.024),('Rim',.03),('Gel',.056)]
    return sections(state,pixels)


def models(pool):
    src = Sources()
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in states:
            image = src.frame(rsi,state)
            meta = next(s for s in src.metadata[rsi]['states'] if s['name']==state)
            delays = meta.get('delays',[[1]])[0]
            frames = []
            for i in range(len(delays)):
                image = src.frame(rsi,state,frame=i)
                if rsi == ROPE:
                    image = tinted_wax(image,TAN)
                if state == 'thwei_1':
                    combined = src.frame(rsi,'crystal').copy()
                    combined.alpha_composite(image)
                    assert np.array_equal(np.asarray(combined),np.asarray(image))
                pixels = np.asarray(image)
                field,levels = profile(state,pixels)
                parts = []
                for j,(rect,index) in enumerate(rectangles(np.where(pixels[:,:,3]>0,field,0))):
                    label,height = levels[index-1]
                    face = pool.crop(state.replace('_','')+f'Frame{i}Facet{j}',image,rect)
                    parts.append(box(label,rect,0,height,'#FFFFFF',face))
                verify_top_projection(pool,parts,pixels,state)
                frames.append(dict(parts=parts))
            poses[state] = dict(frames=frames,delays=delays)
        yield dict(type='cmu3DModel',id='CMU3DMapHunterAid'+owner,label=owner,status='draft',
                   sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=rsi,
                   referenceState=states[0],sourceDirections=1,sourceSpriteRotates=True,
                   useEntityRotation=True,sourceSpriteOffset='0,0',placement='surface',
                   parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
                   description='Loose hunter supplies. See SOURCES_MAP_HUNTERAID.md.')


def author(check):
    pool = FixtureSurfaces('HunterAid',36864,53247,check,reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_hunteraid.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
