"""Dropped glasses and goggles with stock lens opacity."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_eyewear.yml'
ROOT = '_RMC14/Objects/Clothing/Eyes/Glasses/'
OWNERS = {
    'CMGlassesSecurity': 'security_glasses.rsi',
    'RMCGlassesAviators': 'aviators.rsi',
    'RMCGlassesAviatorsSilver': 'aviators_silver.rsi',
    'RMCGlassesJensen': 'jensen_shades.rsi',
    'RMCGlassesMarineRpg': 'rpglasses.rsi',
    'RMCGlassesMonocle': 'monocle.rsi',
    'RMCGlassesReagentHUDGlasses': 'reagenthud.rsi',
    'RMCGlassesSecurityBlue': 'security_glasses_blue.rsi',
    'RMCGlassesTriMaxBlack': 'trimax_black_glasses.rsi',
    'RMCGogglesKutjevo': 'kutjevo_goggles.rsi',
    'RMCHippieGlassesGreen': 'Hippie/hippie_green.rsi',
    'RMCHippieGlassesMidnight': 'Hippie/hippie_midnight.rsi',
    'RMCHipsterGlasses': 'hipster.rsi',
    'RMCSunglassesBig': 'bigsunglasses.rsi',
    'RMCWeldingGogglesSuperior': 'welding_goggles_superior.rsi',
}
TOGGLED = ('RMCGlassesReagentHUDGlasses', 'RMCWeldingGogglesSuperior')


def sections(owner, image):
    y,x = np.indices((32,32))
    l,t,r,b = image.getbbox()
    if owner == 'RMCGlassesMonocle':
        return np.where((x<14)&(y<16),1,2), [('Ring',.047),('Chain',.016)]
    if owner == 'RMCGlassesReagentHUDGlasses':
        return np.select([y>=20,y<13,x>=20,(x>=14)&(x<17)],[1,2,3,4],5), [
            ('Cord',.015),('Aerial',.032),('Housing',.087),('Bridge',.046),('Display',.065)]
    if owner in ('RMCGogglesKutjevo', 'RMCWeldingGogglesSuperior'):
        return np.select([y<t+4,(x<l+2)|(x>=r-2),y>=b-1],[1,2,3],4), [
            ('Strap',.027),('Clasp',.047),('Rim',.078),('Visor',.089)]
    return np.select([y==t,(x<l+2)|(x>=r-3),x==(l+r)//2,y==b-1],[1,2,3,4],5), [
        ('Brow',.052),('Temple',.027),('Bridge',.039),('Rim',.048),('Frame',.045)]


def geometry(pool, owner, state, image):
    pixels = np.asarray(image)
    field, levels = sections(owner,image)
    # Leave the apertures open. Each translucent patch has only one outward face.
    alpha = pixels[:,:,3]
    field = np.where(alpha==255,field,np.where(alpha,alpha.astype(int)+10,0))
    parts = []
    proof = image.copy()
    proof.putalpha(image.getchannel('A').point(lambda a: 255 if a else 0))
    for i,(rect,region) in enumerate(rectangles(field)):
        face = pool.crop(owner+state.replace('-','')+str(i),proof,rect)
        if region>10:
            opacity = region-10
            assert image.crop(rect).getchannel('A').getextrema() == (opacity,opacity)
            parts.append(dict(box('Lens',rect,.032,.036,f'#FFFFFF{opacity:02X}',face),singleSided=True))
        else:
            name,height = levels[region-1]
            parts.append(box(name,rect,0,height,'#FFFFFF',face))
    verify_top_projection(pool,parts,np.asarray(proof),owner+state)
    return parts


def author(check):
    src = Sources()
    pool = FixtureSurfaces('Eyewear',36864,53247,check,reuse_crops=True)
    entries = []
    for owner,sheet in OWNERS.items():
        rsi = ROOT+sheet
        base = src.frame(rsi,'icon')
        states = {}
        for state in (('icon','icon-on') if owner in TOGGLED else ('icon',)):
            metadata = next(s for s in src.metadata[rsi]['states'] if s['name']==state)
            delays = metadata.get('delays',[[1]])[0]
            frames = []
            for i in range(len(delays)):
                image = base if state=='icon' else Image.alpha_composite(base,src.frame(rsi,state,0,i))
                key = state if i==0 else state+'Frame'+str(i)+'Part'
                frames.append(dict(parts=geometry(pool,owner,key,image)))
            states[state] = dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id='CMU3DMapEyewear'+owner,label=owner,status='draft',
                            sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=rsi,
                            referenceState='icon',sourceDirections=1,sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                            parts=states['icon']['frames'][0]['parts'],spriteStates=states,
                            description='See SOURCES_MAP_EYEWEAR.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_eyewear.py', entries, check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
