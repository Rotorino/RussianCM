# CMU14 - map fixture review.
"""Folded mining and Marine uniforms. Worn art remains with the clothing owner."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_tmccuniform.yml'
ROOT = '_RMC14/Objects/Clothing/Uniforms/'
OWNERS = {'Mining':'RMCJumpsuitTMCC', 'Formal':'CMJumpsuitMarineFormal',
          'Spp':'CMJumpsuitSPP', 'Marsoc':'RMCJumpsuitMarsoc', 'Jungle':'JumpsuitMarine'}
SOURCES = {'Mining': ROOT+'Civilian/tartarus_mining.rsi',
           **{pattern: ROOT+'Marine/standard/'+pattern.lower()+'.rsi'
              for pattern in ('Jungle', 'Desert', 'Snow', 'Classic', 'Urban')},
           'Formal': ROOT+'Marine/formal.rsi', 'Spp': ROOT+'SPP/uniform.rsi',
           'Marsoc': ROOT+'marsoc.rsi'}


def garment(pool, pattern, image):
    y,x = np.indices((32,32))
    y -= image.getbbox()[1]
    mining = pattern == 'Mining'
    field = np.select([y < 2, (y < 7) & (abs(x-15) > 3),
                       (y >= (10 if mining else 9)) & (abs(x-15) >= 4),
                       y >= (10 if mining else 9), x == 15], [1,2,3,4,5], 6)
    sections = [('Collar',.043), ('Sleeve',.021), ('Pocket',.041),
                ('Folded trousers',.036), ('Placket',.035), ('Shirt',.031)]
    parts = []
    for i,(rect,index) in enumerate(rectangles(np.where(np.asarray(image)[:,:,3],field,0))):
        label,height = sections[index-1]
        l,t,r,b = rect
        ink = pool.crop(pattern+'Part'+str(i),image,rect)
        parts.append(part(label,[(l-16)/32,(16-b)/32,0],[(r-16)/32,(16-t)/32,height],
                          '#FFFFFF',surface=ink,surfaceAxis='XY'))
    return parts


def author(check):
    pool = FixtureSurfaces('TmccUniform',36864,53247,check,reuse_crops=True)
    source = Sources()
    models = []
    for pattern,rsi in SOURCES.items():
        parts = garment(pool,pattern,source.frame(rsi,'icon'))
        owner = OWNERS.get(pattern,'JumpsuitMarine')
        models.append(dict(type='cmu3DModel',id='CMU3DMapFoldedUniform'+pattern,
                           label=pattern+' uniform',status='draft',
                           sourcePrototypes=[owner] if pattern in OWNERS else [],
                           referencePrototype=owner,referenceRsi=rsi,referenceState='icon',sourceDirections=1,
                           sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                           parts=parts,spriteStates={'icon':dict(frames=[dict(parts=parts)],delays=[1])},
                           description='See SOURCES_MAP_TMCCUNIFORM.md.'))
    pool.finish()
    export_batch(MODEL,'author_map_tmccuniform.py',models,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
