"""Dropped portable lights and stock chemistry bottles."""
import argparse

import numpy as np
from PIL import Image, ImageColor

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_drops.yml'
BOTTLE = 'Objects/Specific/Chemistry/pills_canister.rsi'
LIGHTS = {
    'CMFlare': ('_RMC14/Objects/Misc/flares.rsi', '#FFA7A7', 10),
    'RuMCFlareWhite': ('_RuMC14/Objects/Misc/flares.rsi', '#F5E6C8', 10),
    'RMCFlareCAS': ('_RMC14/Objects/Misc/cas_flares.rsi', '#A7FFA7', 8),
}
BOTTLES = ['PillCanisterTricordrazine','AU14PillBottleSpaceDrugs','AU14DrugDealerDrugBottle']


def glow(base, flame, tint):
    # Clyde applies layer modulation in linear space before alpha blending.
    shell, fire = np.asarray(base), np.asarray(flame)
    linear = np.vectorize(bm.linear)
    rgb = linear(fire[:,:,:3] / 255) * linear(np.array(ImageColor.getrgb(tint)) / 255)
    alpha = fire[:,:,3:4] / 255
    light = np.where(shell[:,:,3:4] > 0, rgb*alpha + linear(shell[:,:,:3]/255)*(1-alpha), rgb)
    srgb = np.where(light <= .0031308, 12.92*light, 1.055*light**(1/2.4)-.055)
    return Image.fromarray(np.dstack((np.rint(255*srgb).astype(np.uint8), np.maximum(fire[:,:,3],shell[:,:,3]))))


def shape(pool, name, image, bottle=False):
    y,x = np.indices((32,32))
    left,top,right,bottom = image.getbbox()
    if bottle:
        field = np.select([y < 13, y == 13, y >= 19, (x < 14) | (x > 16)], [1,2,3,4], 5)
        levels = [('Cap',.184),('Seal',.146),('Foot',.131),('Glass',.112),('Label',.168)]
    else:
        field = np.select([x <= left+1, x >= right-3, (y == top) | (y == bottom-1),
                           (x == left+5) | (x == right-4)], [1,2,3,4], 5)
        levels = [('End',.082),('Tip',.089),('Round edge',.075),('Band',.128),('Body',.116)]
    pixels = np.asarray(image)
    parts = []
    for i,(rect,region) in enumerate(rectangles(np.where(pixels[:,:,3],field,0))):
        label,height = levels[region-1]
        face = pool.crop(name+'Face'+str(i),image,rect)
        parts.append(box(label,rect,0,height,'#FFFFFF',face))
    verify_top_projection(pool,parts,pixels,name)
    return parts


def burning(pool, name, parts, base, flame, color):
    lit = glow(base,flame,color)
    mask = np.asarray(flame)[:,:,3] > 0
    result = list(parts)
    for row in np.flatnonzero(mask.any(axis=1)):
        y = int(row)
        height = .14 + max(0, 18-y)/32
        edges = np.flatnonzero(np.diff(np.r_[False, mask[y], False]))
        for i, (x,end) in enumerate(edges.reshape(-1,2)):
            rect = (int(x),y,int(end),y+1)
            ink = pool.crop(name+'Glow'+str(y)+'x'+str(i),lit,rect)
            result.append(box('Flame',rect,.08 if y >= 16 else height-1.05/32,height,'#FFFFFF',ink))
    verify_top_projection(pool,result,np.asarray(lit),name)
    return result


def author(check):
    src = Sources()
    pool = FixtureSurfaces('Drops',36864,53247,check,reuse_crops=True)
    entries = []
    for owner in [*LIGHTS, BOTTLES[0]]:
        if owner in LIGHTS:
            rsi,color,count = LIGHTS[owner]
            base = 'flare'
            image = src.frame(rsi,base)
            assert not src.frame(rsi,'overlay').getbbox()
            parts = shape(pool,owner,image)
            spent = Image.alpha_composite(image,src.frame(rsi,'flare_spent'))
            frames = [dict(parts=burning(pool,owner+'Frame'+str(i),parts,image,
                                         src.frame(rsi,'flare_flame',frame=i),color)) for i in range(count)]
            poses = dict(flare=dict(frames=[dict(parts=parts)],delays=[1]),
                         flare_spent=dict(frames=[dict(parts=shape(pool,owner+'Spent',spent))],delays=[1]),
                         flare_flame=dict(frames=frames,delays=[.1]*count))
            owners = [owner]
        else:
            base, rsi, owners = 'pill_canister', BOTTLE, BOTTLES
            parts = shape(pool,owner,src.frame(rsi,base),bottle=True)
            poses = {base:dict(frames=[dict(parts=parts)],delays=[1])}
        entries.append(dict(type='cmu3DModel',id='CMU3DMapDrop'+owner, label='Flare' if owner in LIGHTS else 'Pill bottle',
                            status='draft',sourcePrototypes=owners,referencePrototype=owner,referenceRsi=rsi,
                            referenceState=base,sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,
                            useEntityRotation=True,placement='surface',parts=parts,spriteStates=poses,
                            description='See SOURCES_MAP_DROPS.md.'))
    pool.finish()
    export_batch(MODEL,'author_map_drops.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
