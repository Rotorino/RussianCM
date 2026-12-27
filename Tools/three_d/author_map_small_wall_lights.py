"""Build the station's small replaceable wall lamps at their native 38-pixel frame size."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch, RSI_YAW_OFFSET
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_small_wall_lights.yml'
RSI = 'Structures/Wallmounts/Lighting/light-small.rsi'
PROTOTYPES = ['PoweredDimSmallLight','PoweredSmallLight']
DIRECTIONS = ('South','North','East','West')


def models(pool):
    source = Sources()
    ids = ['CMU3DMapSmallWallLight'+name for name in DIRECTIONS]
    for direction,mid in enumerate(ids):
        socket = source.frame(RSI,'empty',direction)
        center = socket.width/2
        left,top,right,bottom = socket.getbbox()
        shift = ((0,.5-(center-top)/32),(0,-.5-(center-bottom)/32),
                 (-.5-(left-center)/32,0),(.5-(right-center)/32,0))[direction]
        housing = np.asarray(socket)[:,:,3] > 0
        glow = source.frame(RSI,'glow',direction)
        glass = np.asarray(glow)[:,:,3] > 0
        poses = {}
        for state in ('base','empty','broken','burned','glow'):
            image = source.frame(RSI,state,direction)
            if state=='glow':
                image = Image.alpha_composite(source.frame(RSI,'base',direction),glow)
            pixels = np.asarray(image)
            opaque = pixels[:,:,3] > 0
            assert np.all(pixels[:,:,3][opaque]==255)
            parts, proof = [], []
            for label,mask,low,high in [('Socket',housing & ~glass,1.9,2.035),
                                       ('Bulb neck',~housing & ~glass,1.94,2.00),
                                       ('Bulb',glass,1.925,2.02)]:
                used = opaque & mask
                for color in np.unique(pixels[used],axis=0):
                    rgba = '#%02X%02X%02X' % tuple(color[:3])
                    selected = np.where((used & (pixels==color).all(axis=2))[:,:,None],pixels,0)
                    region = Image.fromarray(selected)
                    luminous = state=='glow' and label=='Bulb'
                    for rect in alpha_rectangles(region):
                        x0,y0,x1,y1 = rect
                        lo = [(x0-center)/32,(center-y1)/32,low]
                        hi = [(x1-center)/32,(center-y0)/32,high]
                        proof.append(part(label,lo,hi,rgba))
                        material = {}
                        if luminous:
                            ink = pool.crop('Lamp'+rgba[1:],image,(x0,y0,x0+1,y0+1))
                            material = dict(surface=ink,surfaceAxis='XY',unshaded=True)
                        parts.append(part(label,[lo[0]+shift[0],lo[1]+shift[1],low],
                                          [hi[0]+shift[0],hi[1]+shift[1],high],
                                          '#FFFFFF' if luminous else rgba,**material))
            verify_top_projection(pool,proof,pixels,state+DIRECTIONS[direction])
            poses[state] = dict(frames=[dict(parts=parts)],delays=[1])
        yield dict(type='cmu3DModel',id=mid,label='Small wall light '+DIRECTIONS[direction],status='draft',
                   sourcePrototypes=PROTOTYPES if direction==0 else [],referencePrototype='PoweredSmallLight',
                   referenceRsi=RSI,referenceState='glow',sourceDirections=4,referenceDirection=direction,
                   sourceSpriteOffset='0,1',sourceSpriteRotates=True,useEntityRotation=True,
                   directionalModels=ids,yawOffset=RSI_YAW_OFFSET[direction],spriteStates=poses,
                   parts=poses['glow']['frames'][0]['parts'],description='See SOURCES_MAP_SMALL_WALL_LIGHTS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('SmallWallLights',48740,48799,check,reuse_crops=True)
    entries=list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_small_wall_lights.py',entries,check)
