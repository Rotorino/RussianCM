"""Dropped ink stamps and fixed-colour plush toys."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_keepsakes.yml'
PREFIX = 'CMU3DMapKeepsake'
OWNERS = {
    'AU14StampApproved': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-approve',)),
    'CMPlushieBarricade': ('_RMC14/Objects/Fun/plushies.rsi', ('barricade',)),
    'CMPlushieBee': ('_RMC14/Objects/Fun/plushies.rsi', ('bee',)),
    'CMPlushieFarwa': ('_RMC14/Objects/Fun/plushies.rsi', ('farwa',)),
    'CMPlushieRock': ('_RMC14/Objects/Fun/plushies.rsi', ('rock',)),
    'CMStampCE': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-ce',)),
    'CMStampCMB': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-cmb',)),
    'CMStampCMO': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-cmo',)),
    'CMStampCMP': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-hos',)),
    'CMStampCO': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-hop',)),
    'CMStampLiaison': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-we_ya',)),
    'CMStampMarine': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-marine',)),
    'CMStampProvost': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-provost',)),
    'CMStampQM': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-ro',)),
    'CMStampWeYa': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-we_ya',)),
    'RCMPlushieRounyLizard': ('_RMC14/Objects/Fun/plushies.rsi', ('rouny_plushie',)),
    'RMCStampCLF': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-clf',)),
    'RMCStampFreePress': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-free-press',)),
    'RMCStampSPP': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-spp',)),
    'RMCStampTSE': ('_RMC14/Objects/Misc/paper.rsi', ('stamp-tse',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if 'Stamp' in owner:
        return np.select([y>=17,y>=15,y>=13,y==10],[1,2,3,4],5), [
            ('Rubber foot',0,.036),('Plate',0,.063),('Stem',.024,.095),
            ('Grip edge',.034,.128),('Knob',.024,.15)]
    # Use distance from the cut edge to round the stuffing, including ears
    # and narrow appendages. The barricade has a shallower quilted profile.
    rsi = OWNERS[owner][0]
    mask = np.asarray(Sources().frame(rsi,state))[:,:,3]>0
    field = mask.astype(int)
    for _ in range(2):
        pad = np.pad(mask,1)
        mask = pad[:-2,1:-1]&pad[2:,1:-1]&pad[1:-1,:-2]&pad[1:-1,2:]
        field += mask
    depth = .16 if state=='barricade' else .27
    return field, [('Seam' if i==0 else 'Stuffing',depth*low,depth*high)
                   for i,(low,high) in enumerate(((.19,.65),(.055,.88),(0,1)))]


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
    pool = FixtureSurfaces('Keepsake',49798,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_KEEPSAKES.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_keepsakes.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
