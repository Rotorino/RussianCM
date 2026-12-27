# CMU14 - map fixture review.
"""Dropped gloves and whistles. Equipped and in-hand art remains stock."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_handwear.yml'
SOURCES = {
    'CMU14/Clothing/Hands/black-fingerless.rsi': ['AU14PVEHandsFingerlessBlackGloves'],
    'CMU14/Clothing/Hands/brown-fingerless.rsi': ['AU14PVEHandsFingerlessBrownGloves'],
    '_RMC14/Objects/Clothing/Hands/Gloves/black.rsi': ['CMHandsBlackMarine', 'RMCHandsCombat'],
    '_RMC14/Objects/Clothing/Hands/Gloves/latex.rsi': ['CMHandsLatex', 'RMCHandsLatexMarine'],
    '_RMC14/Objects/Clothing/Hands/Gloves/light_brown.rsi': ['CMHandsLightBrown'],
    '_RMC14/Objects/Clothing/Hands/Gloves/white.rsi': ['CMHandsWhite'],
    'Clothing/Hands/Gloves/Boxing/boxingblue.rsi': ['ClothingHandsGlovesBoxingBlue'],
    'Clothing/Hands/Gloves/Boxing/boxinggreen.rsi': ['ClothingHandsGlovesBoxingGreen'],
    'Clothing/Hands/Gloves/Boxing/boxingred.rsi': ['ClothingHandsGlovesBoxingRed'],
    'Clothing/Hands/Gloves/Boxing/boxingyellow.rsi': ['ClothingHandsGlovesBoxingYellow'],
    'Clothing/Hands/Gloves/Color/yellow.rsi': ['ClothingHandsGlovesColorYellow'],
    'Clothing/Hands/Gloves/latex.rsi': ['ClothingHandsGlovesLatex'],
    'Clothing/Hands/Gloves/leather.rsi': ['ClothingHandsGlovesLeather'],
    '_RMC14/Objects/Clothing/Hands/Gloves/veteran.rsi': ['RMCHandsVeteran'],
    '_RMC14/Objects/Clothing/Hands/Gloves/cbrn.rsi': ['RMCHandsVeteranCBRN'],
    '_RMC14/Objects/Clothing/Hands/Gloves/insulated.rsi': ['RMCHandsVeteranInsulated'],
    '_RMC14/Objects/Clothing/Hands/Gloves/gauntlets.rsi': ['RMCHandsVeteranPMCCommando'],
    '_RMC14/Objects/Devices/whistle.rsi': ['RMCWhistle'],
}


def profile(rsi, image):
    y,x = np.indices((32,32))
    if rsi.endswith('/whistle.rsi'):
        radius = (x-18)**2 + (y-19)**2
        return np.select([y < 16, (y < 18) & (x >= 15), radius <= 7, radius <= 19],
                         [1,2,3,4],5), [('Mouthpiece',.033), ('Air slot',.044),
                                        ('Barrel crown',.091), ('Barrel',.077), ('Rim',.057)]
    if '/Boxing/' in rsi:
        near = (x-16)**2 + (y-17)**2
        far = (x-10)**2 + (y-15)**2
        return np.select([near <= 9, near <= 23, x >= 22, far <= 7, x <= 10, y <= 12],
                         [1,2,3,4,5,6],7), [('Knuckle dome',.152), ('Padding',.123),
                                           ('Far wrist',.041), ('Far knuckles',.098),
                                           ('Near wrist',.039), ('Far glove',.076), ('Palm',.083)]
    _,top,_,bottom = image.getbbox()
    # The pair fans outward from the cuffs, with the thumb of each glove inside.
    mid = np.abs(x-15.5)
    length = bottom-top
    u = (y-top)/length
    field = np.select([u < .19, (mid < 3) & (u > .53), (u > .65) | (mid > 11),
                       (mid < 4) & (u < .48), (mid >= 4) & (mid < 9) & (u < .56)],
                      [1,2,3,4,5],6)
    depth = .54 if 'latex' in rsi else 1.3 if 'insulated' in rsi or 'gauntlets' in rsi else 1
    return field, [(label,round(z*depth,6)) for label,z in [
        ('Cuff',.038), ('Thumb',.023), ('Fingers',.017), ('Overlapping wrist',.047),
        ('Knuckles',.034), ('Palm',.027)]]


def geometry(pool, name, rsi, image):
    field,levels = profile(rsi,image)
    alpha = np.asarray(image)[:,:,3]
    assert set(np.unique(alpha)) == {0,255}
    parts = []
    for i,(rect,index) in enumerate(rectangles(np.where(alpha,field,0))):
        l,t,r,b = rect
        surface = pool.crop(name+'Part'+str(i),image,rect)
        label,z = levels[index-1]
        parts.append(part(label,[(l-16)/32,(16-b)/32,0],[(r-16)/32,(16-t)/32,z],
                          '#FFFFFF',surface=surface,surfaceAxis='XY'))
    return parts


def author(check):
    pool = FixtureSurfaces('Handwear',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for rsi,owners in SOURCES.items():
        owner = owners[0]
        state = 'whistle' if owner == 'RMCWhistle' else 'icon'
        parts = geometry(pool,owner,rsi,src.frame(rsi,state))
        entries.append(dict(type='cmu3DModel',id='CMU3DMapHandwear'+owner,label=owner+' dropped',
                            status='draft',sourcePrototypes=owners,referencePrototype=owner,
                            referenceRsi=rsi,referenceState=state,sourceDirections=1,sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                            parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                            description='See SOURCES_MAP_HANDWEAR.md.'))
    pool.finish()
    export_batch(MODEL,'author_map_handwear.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
