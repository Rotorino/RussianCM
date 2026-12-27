"""Directional strip curtains. Each source alpha is carried by one outside face."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_plastic_flaps.yml'
OWNERS = ['PlasticFlapsClear','PlasticFlapsAirtightClear','PlasticFlapsAirtightOpaque']
RSI = 'Structures/Specific/plastic-flaps.rsi'
STATE = 'plasticflaps'
IDS = ['CMU3DMapPlasticFlaps'+s for s in ('South','North','East','West')]


def curtain(pool, source, direction):
    image = source.frame(RSI, STATE, direction).copy()
    alpha = np.asarray(image)[:,:,3].astype(int)
    y,x = np.indices(alpha.shape)
    # The end views have vertical rails. Keep the shared middle pane between
    # the two rails recessed, with a shallow overlap at the strip boundaries.
    if direction < 2:
        rail = ((y >= 5) & (y < 9)) | ((y >= 16) & (y < 20))
        inset = (y >= 9) & (y < 16)
        strip = (x >= 10) & (x < 21)
    else:
        rail = ((x >= 9) & (x < 13)) | ((x >= 19) & (x < 23))
        inset = (x >= 13) & (x < 19)
        strip = (y >= 10) & (y < 21)
    region = np.where(alpha == 255, np.where(rail,1,2), np.where(inset,3,np.where(strip,4,5)))
    sections = [('Clamping rail',-.084,.084), ('Return frame',-.071,.071),
                ('Inset plastic',-.006,.022), ('Central strip',-.025,.003), ('Outer strips',-.012,.016)]
    field = np.where(alpha > 0, region*256 + alpha, 0)
    image.putalpha(255)
    parts = []
    for i, (rect,key) in enumerate(rectangles(field)):
        l,t,r,b = rect
        index,opacity = divmod(key,256)
        label,front,back = sections[index-1]
        surface = pool.crop('D'+str(direction)+'Piece'+str(i), image, rect)
        color = '#FFFFFF' if opacity == 255 else f'#FFFFFF{opacity:02X}'
        parts.append(part(label, [(l-16)/32,front,(32-b)/32], [(r-16)/32,back,(32-t)/32],
                          color, surface=surface, surfaceAxis='XZ',
                          **({'singleSided':True} if opacity < 255 else {})))
    return parts


def author(check):
    pool = FixtureSurfaces('PlasticFlaps', 49798, 53247, check, reuse_crops=True)
    source = Sources()
    models = []
    for i,name in enumerate(IDS):
        parts = curtain(pool,source,i)
        models.append(dict(type='cmu3DModel', id=name, label='Plastic strip curtain', status='draft',
                           sourcePrototypes=OWNERS if i == 0 else [], referenceRsi=RSI, referenceState=STATE,
                           description='See SOURCES_MAP_PLASTIC_FLAPS.md for rail profiles and source opacity.',
                           referenceDirection=i, directionalModels=IDS, yawOffset=RSI_YAW_OFFSET[i],
                           sourceDirections=4, sourceSpriteRotates=True, sourceSpriteOffset=[0,0],
                           parts=parts, spriteStates={STATE:dict(delays=[1],frames=[dict(parts=parts)])}))
    pool.finish()
    export_batch(MODEL, 'author_map_plastic_flaps.py', models, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
