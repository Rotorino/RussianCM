"""Desk folders, folded map and printed sheet."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_officepaper.yml'
PREFIX = 'CMU3DMapOfficePaper'
OWNERS = {
    'AU14IEDGuide': ('_RMC14/Objects/Misc/paper.rsi', ('paper', 'paper_words')),
    'BoxFolderBlueThreePapers': ('Objects/Misc/folders.rsi', ('folder-colormap', 'folder-overlay-paper')),
    'BoxFolderGreen': ('Objects/Misc/folders.rsi', ('folder-colormap', 'folder-overlay-paper')),
    'CMUGalaxyMap': ('CMU14/HunterShip/obj/items/paper.rsi', ('map',)),
}
TINTS = {'BoxFolderBlueThreePapers': '#355d99', 'BoxFolderGreen': '#43bc38'}


def composite(owner, state, read):
    if owner == 'CMUGalaxyMap':
        return read('map').copy()
    from PIL import Image

    base, overlay = OWNERS[owner][1]
    image = read(base).copy()
    if owner in TINTS:
        rgba = np.array(image)
        tint = np.array(list(bytes.fromhex(TINTS[owner][1:]))) / 255

        def linear(v):
            return np.where(v <= .04045, v/12.92, ((v+.055)/1.055)**2.4)

        value = linear(rgba[:,:,:3]/255) * linear(tint)
        rgba[:,:,:3] = np.rint(255*np.where(value<=.0031308,12.92*value,1.055*value**(1/2.4)-.055))
        image = Image.fromarray(rgba)
        image.alpha_composite(read('folder-base'))
    if state == overlay:
        image.alpha_composite(read(overlay))
    return image


def sections(owner, state):
    y,x = np.indices((32,32))
    if state.startswith('folder-'):
        return np.select([x<=10,x>=20,y<12,y>=21],[1,2,3,4],5), [
            ('Binding',0,.036),('Page edges',0,.021 if state=='folder-overlay-paper' else .026),
            ('Tab',0,.024),('Cover edge',0,.025),('Front cover',0,.032)]
    if state=='map':
        return np.select([(x==12)|(x==21),y>22,(x<12)|(x>21)],[1,2,3],4), [
            ('Fold',0,.021),('Lower edge',0,.008),('Side panel',0,.013),('Chart',0,.017)]
    from author_map_letterhead import sections as sheet
    return sheet(owner,state)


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
    pool = FixtureSurfaces('OfficePaper',36864,53247,check,reuse_crops=True)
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
            description='See SOURCES_MAP_OFFICEPAPER.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_officepaper.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
