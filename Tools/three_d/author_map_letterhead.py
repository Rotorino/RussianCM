"""Letterheads, corporate forms and colored paper."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_letterhead.yml'
PREFIX = 'CMU3DMapLetterhead'
OWNERS = {
    'CMUPaperARBITER': ('_RMC14/Objects/Misc/paper.rsi', ('paper', 'paper_faction_words')),
    'CMUPaperCream': ('_RMC14/Objects/Misc/paper.rsi', ('paper', 'paper_words')),
    'CMUPaperFBI': ('_RMC14/Objects/Misc/paper.rsi', ('paper', 'paper_faction_words')),
    'CMUPaperIHRO': ('_RMC14/Objects/Misc/paper.rsi', ('paper', 'paper_faction_words')),
    'CMUPaperSEEGSON': ('_RMC14/Objects/Misc/paper.rsi', ('paper', 'paper_faction_words')),
    'CMUPaperUN': ('_RMC14/Objects/Misc/paper.rsi', ('paper', 'paper_faction_words')),
    'CMUPaperYellow': ('_RMC14/Objects/Misc/paper.rsi', ('paper', 'paper_words')),
    'CMUResearchGrant': ('_RMC14/Objects/Misc/paper.rsi', ('paper_wy', 'paper_wy_grant')),
    'CMUWYPaper': ('_RMC14/Objects/Misc/paper.rsi', ('paper_wy', 'paper_wy_words')),
}
HEADERS = {
    'CMUPaperARBITER': 'arbiter_letterhead',
    'CMUPaperFBI': 'fbi_letterhead',
    'CMUPaperIHRO': 'ihro_letterhead',
    'CMUPaperSEEGSON': 'seegson_letterhead',
    'CMUPaperUN': 'un_letterhead',
}
TINTS = {'CMUPaperCream': '#e3cfae', 'CMUPaperYellow': '#dcbc65'}


def composite(owner, state, read):
    from PIL import Image

    base, writing = OWNERS[owner][1]
    if state not in (base, writing):
        raise ValueError(state)
    image = read(base).copy()
    if state == writing:
        image.alpha_composite(read(writing))
    if owner in TINTS:
        rgba = np.array(image)
        tint = np.array(list(bytes.fromhex(TINTS[owner][1:]))) / 255

        def linear(v):
            return np.where(v <= .04045, v/12.92, ((v+.055)/1.055)**2.4)

        value = linear(rgba[:,:,:3]/255) * linear(tint)
        rgba[:,:,:3] = np.rint(255*np.where(value<=.0031308,12.92*value,1.055*value**(1/2.4)-.055))
        image = Image.fromarray(rgba)
    if owner in HEADERS:
        image.alpha_composite(read(HEADERS[owner]))
    return image


def sections(owner, state):
    y,x = np.indices((32,32))
    return np.select([y==24,(y<13)&(x>18)],[1,2],3), [
        ('Paper edge',0,.003),('Turned corner',0,.007),('Sheet',0,.004)]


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
    pool = FixtureSurfaces('Letterhead',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in states:
            src.frame(rsi,state)
            delays = next(s for s in src.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            frames = [dict(parts=geometry(pool,owner,state,i,composite(owner,state,lambda name: src.frame(rsi,name)))) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=[owner],
            referencePrototype=owner,referenceRsi=rsi,referenceState=states[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_LETTERHEAD.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_letterhead.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
