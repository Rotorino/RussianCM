"""Dropped backpacks and satchels with storage overlays and map camouflage."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_carrybags.yml'
PREFIX = 'CMU3DMapCarryBag'
OWNERS = {
    'CMBackpack': ('_RMC14/Objects/Clothing/Back/Backpacks/Civilians/standard.rsi', ('icon', 'open', 'closed')),
    'CMBackpackMarine': ('_RMC14/Objects/Clothing/Back/Backpacks/Marines/standard/jungle-desert-classic.rsi', ('icon', 'open', 'closed')),
    'CMBackpackMarineSnow': ('_RMC14/Objects/Clothing/Back/Backpacks/Marines/standard/snow-urban.rsi', ('icon', 'open', 'closed')),
    'CMBackpackWelder': ('_RMC14/Objects/Clothing/Back/Backpacks/Marines/welder/jungle-desert-classic.rsi', ('icon', 'open', 'closed')),
    'CMBackpackWelderSnow': ('_RMC14/Objects/Clothing/Back/Backpacks/Marines/welder/snow-urban.rsi', ('icon', 'open', 'closed')),
    'CMSatchelMarine': ('_RMC14/Objects/Clothing/Back/Satchels/Marines/standard/jungle-desert-classic.rsi', ('icon', 'open', 'closed')),
    'CMSatchelMarineSnow': ('_RMC14/Objects/Clothing/Back/Satchels/Marines/standard/snow-urban.rsi', ('icon', 'open', 'closed')),
    'CMUDrugDealerDrugBackpack': ('Clothing/Back/Satchels/smuggler.rsi', ('icon',)),
    'ClothingBackpackDuffelSurgeryFilled': ('Clothing/Back/Duffels/medical.rsi', ('icon',)),
    'ClothingBackpackHydroponics': ('Clothing/Back/Backpacks/hydroponics.rsi', ('icon',)),
    'ClothingBackpackWaterTank': ('Clothing/Back/Backpacks/waterbackpack.rsi', ('icon',)),
    'RMCBackpackRCMSmall': ('_RMC14/Objects/Clothing/Back/Backpacks/RCM/small.rsi', ('icon', 'open', 'closed')),
    'RMCSatchelLightpack': ('_RMC14/Objects/Clothing/Back/Satchels/Other/lightpack.rsi', ('icon', 'open', 'closed')),
    'RMCSatchelLightpackWelder': ('_RMC14/Objects/Clothing/Back/Satchels/Other/lightpack_welder.rsi', ('icon', 'open', 'closed')),
    'RMCSatchelMarineLogisticsBig': ('_RMC14/Objects/Clothing/Back/Satchels/Marines/big/jungle-desert-classic.rsi', ('icon', 'open', 'closed')),
    'RMCSatchelMarineLogisticsBigSnow': ('_RMC14/Objects/Clothing/Back/Satchels/Marines/big/snow-urban.rsi', ('icon', 'open', 'closed')),
    'RMCSatchelNorm': ('_RMC14/Objects/Clothing/Back/Satchels/Civilians/norm.rsi', ('icon', 'open', 'closed')),
    'RMCSatchelSPPWelder': ('_RMC14/Objects/Clothing/Back/Satchels/SPP/welder.rsi', ('icon', 'open', 'closed')),
    'RMCSatchelWelderChestrig': ('_RMC14/Objects/Clothing/Back/Satchels/Marines/welder_chestrig.rsi', ('icon', 'open', 'closed')),
}


def sections(owner, state, image):
    # Lay the sewn front upward. Follow the silhouette at each row so
    # straps stay shallow along the curved outer edges.
    opacity = np.asarray(image)[:,:,3]
    y,x = np.indices(opacity.shape)
    left,top,right,bottom = image.getbbox()
    margin = np.minimum(x-opacity.astype(bool).argmax(axis=1)[:,None],
                        opacity.shape[1]-1-x-opacity[:,::-1].astype(bool).argmax(axis=1)[:,None])
    seam = (margin < 2) | (y < top+2) | (y >= bottom-2)
    pouch = (margin >= 4) & (y >= top+(bottom-top)*.52) & (y < bottom-3)
    height = .245 if 'Backpack' in owner else .19
    if state=='closed':
        height += .05
    return np.where(seam,1,np.where(pouch,3,2)), [
        ('Edge binding',0,.071), ('Main compartment',0,height),
        ('Outer pocket',0,height+.045)]


def composite(src, rsi, state):
    image = src.frame(rsi,'icon').copy()
    if state!='icon':
        image.alpha_composite(src.frame(rsi,state))
    return image


def geometry(pool, owner, state, frame, image):
    field, levels = sections(owner,state,image)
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
    pool = FixtureSurfaces('CarryBag',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in states:
            src.frame(rsi,state)
            delays = next(s for s in src.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            frames = [dict(parts=geometry(pool,owner,state,i,composite(src,rsi,state))) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        refs = [] if owner.endswith('Snow') else [owner]
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=refs,
            referencePrototype=owner.removesuffix('Snow'),referenceRsi=rsi,referenceState=states[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_CARRYBAGS.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_carrybags.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
