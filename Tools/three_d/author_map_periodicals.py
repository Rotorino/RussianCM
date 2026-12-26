"""Boots and Orrery issues, manuals and a bound tome."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_periodicals.yml'
PREFIX = 'CMU3DMapPeriodical'
OWNERS = {
    'AU14GuidebookLawColonial': ('CMU14/Objects/Misc/Books/cclaw.rsi', ('icon',)),
    'RMCBibleHEFA': ('_RMC14/Objects/Misc/Books/Tomes/hefa.rsi', ('icon',)),
    'RMCIntelTechnicalManual': ('_RMC14/Objects/Misc/Books/Other/book.rsi', ('icon',)),
    'RMCMagazineBootsN117': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-1',)),
    'RMCMagazineBootsN120': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-1',)),
    'RMCMagazineBootsN125': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-1',)),
    'RMCMagazineBootsN150': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-1',)),
    'RMCMagazineBootsN160': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-1',)),
    'RMCMagazineBootsN54': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-1',)),
    'RMCMagazineBootsN58': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-1',)),
    'RMCMagazineWeYaOrrery': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-2',)),
    'RMCMagazineWeYaOrreryN175': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-2',)),
    'RMCMagazineWeYaOrreryN184': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-2',)),
    'RMCMagazineWeYaOrreryN202': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-2',)),
    'RMCMagazineWeYaOrreryN220': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-2',)),
    'RMCMagazineWeYaOrreryN34': ('_RMC14/Objects/Misc/boots_magazine.rsi', ('icon-2',)),
}


def sections(owner, state):
    y,x = np.indices((32,32))
    if state in ('icon-1','icon-2'):
        return np.select([x==22,x==21,y==24],[1,2,3],4), [
            ('Leaf edges',0,.019),('Fold highlight',0,.028),('Cover lip',0,.021),('Printed cover',0,.025)]
    if owner == 'RMCBibleHEFA':
        return np.select([x<13,y==24,y==23,y==22,y==21,y==20],[1,2,3,4,5,6],7), [
            ('Binding',0,.146),('Back board',0,.029),('Lower pages',0,.057),('Ribbon',0,.082),
            ('Upper pages',0,.101),('Front board edge',0,.126),('Embossed cover',0,.138)]
    return np.select([x<13,y==24,y==23,y==22],[1,2,3,4],5), [
        ('Binding',0,.099),('Back board',0,.024),('Page block',0,.053),
        ('Front board edge',0,.079),('Printed cover',0,.091)]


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
    pool = FixtureSurfaces('Periodical',36864,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_PERIODICALS.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_periodicals.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
