# CMU14 - map fixture review.
"""Stock world art for unpacked candy, cookies and filled pastries."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_sweets.yml'
SOURCES = {
    'CMUMREFoodTWELemonDropCandy': ('CMU14/Objects/Consumable/MRE/mre_twe.rsi','lemondrop'),
    'FoodBakedCookie': ('Objects/Consumable/Food/Baked/misc.rsi','COOKIE!!!'),
    'RMCFoodDonkpocket': ('_RMC14/Objects/Consumable/Food/donk_pocket.rsi','donkpocket'),
}


def geometry(owner,image):
    pixels = np.asarray(image)
    mask = pixels[:,:,3]!=0
    assert np.all(pixels[:,:,3][mask]==255)
    colors = np.where(mask,pixels.copy().view('<u4').reshape(32,32),0)
    # Round the sweet and leave a crimped border around the pastry filling.
    # The cookie's edge is thin and the darker chips sit proud of the crumb.
    y,x = np.indices(mask.shape)
    if owner=='FoodBakedCookie':
        field = np.where(y>=16,1,np.where(pixels[:,:,0]<100,2,3))
        levels = [('Edge',.031),('Chip',.053),('Crumb',.045)]
    elif owner=='RMCFoodDonkpocket':
        field = np.where((x<12)|(x>=20)|(y<14)|(y>=18),1,2)
        levels = [('Crimp',.04),('Pocket',.082)]
    else:
        field = np.where((x-15.5)**2+(y-15.5)**2>4,1,2)
        levels = [('Bevel',.064),('Candy',.102)]
    parts = []
    for i,(label,height) in enumerate(levels,1):
        for (l,t,r,b),_ in rectangles(np.where(field==i,colors,0)):
            ink = '#%02X%02X%02X' % tuple(pixels[t,l,:3])
            parts.append(part(label,[(l-16)/32,(16-b)/32,0],[(r-16)/32,(16-t)/32,height],ink))
    return parts


def author(check):
    src = Sources()
    entries = []
    for owner,(rsi,state) in SOURCES.items():
        parts = geometry(owner,src.frame(rsi,state))
        entries.append(dict(type='cmu3DModel',id='CMU3DMapSweet'+owner,label=owner,status='draft',
                            sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=rsi,
                            referenceState=state,referenceDirection=0,sourceDirections=1,
                            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                            placement='surface',parts=parts,
                            spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                            description='See SOURCES_MAP_SWEETS.md.'))
    export_batch(MODEL,'author_map_sweets.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
