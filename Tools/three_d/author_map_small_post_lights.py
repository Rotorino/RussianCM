"""Build the floor-standing small post from the powered-light base and glow layers."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_small_post_lights.yml'
RSI = 'Structures/Lighting/LightPosts/small_light_post.rsi'
PROTOTYPES = ['LightPostSmall','PoweredLightPostSmall']


def post(pool):
    source = Sources()
    poses = {}
    y,x = np.indices((32,32))
    for state in ('base','empty','broken','burned','glow'):
        frame = source.frame(RSI,state)
        lamp = np.asarray(frame)[:,:,3] > 0 if state == 'glow' else np.zeros(x.shape,bool)
        if state == 'glow':
            frame = Image.alpha_composite(source.frame(RSI,'base'),frame)
        pixels = np.asarray(frame)
        visible = pixels[:,:,3] > 0
        assert np.all(pixels[:,:,3][visible] == 255)
        parts = []
        rebuilt = Image.new('RGBA',frame.size)
        for label, section, radius in (
                ('Upper cap', y <= 12,.154), ('Lens bezel', (y==13)|(y==18),.158),
                ('Lamp band',(y>=14)&(y<=17),.145), ('Pedestal',y>=19,.15)):
            # The two outer pixel columns recede from the curved crown.
            for bevel, inset in (((x<=12)|(x>=19),.026),((x>12)&(x<19),0)):
                mask = visible & section & bevel
                for rgba in np.unique(pixels[mask],axis=0):
                    region = mask & (pixels==rgba).all(axis=2)
                    color = '#%02X%02X%02X' % tuple(rgba[:3])
                    for rect,_ in rectangles(region):
                        left,top,right,bottom = rect
                        front = -radius+inset
                        lit = bool(lamp[top,left])
                        assert (lamp[top:bottom,left:right] == lit).all()
                        material = {}
                        if lit:
                            ink = pool.crop('Glow'+color[1:],frame,(left,top,left+1,top+1))
                            material = dict(surface=ink,surfaceAxis='XZ',unshaded=True)
                        parts.append(part(label,[(left-16)/32,front,(25-bottom)/32],
                                          [(right-16)/32,-front,(25-top)/32],
                                          '#FFFFFF' if lit else color,**material))
                        rebuilt.paste(tuple(rgba),rect)
        projection = np.asarray(rebuilt)
        assert np.array_equal(projection[:,:,3],pixels[:,:,3])
        assert np.array_equal(projection[visible],pixels[visible])
        poses[state] = dict(delays=[1],frames=[dict(parts=parts)])
    return dict(type='cmu3DModel',id='CMU3DMapSmallPostLight',label='Small post light',status='draft',
                sourcePrototypes=PROTOTYPES,referencePrototype=PROTOTYPES[0],referenceRsi=RSI,
                referenceState='glow',sourceDirections=1,sourceSpriteOffset='0,0',
                spriteStates=poses,parts=poses['glow']['frames'][0]['parts'],
                description='See SOURCES_MAP_SMALL_POST_LIGHTS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('SmallPostLights',48700,48739,check,reuse_crops=True)
    model=post(pool)
    pool.finish()
    export_batch(MODEL,'author_map_small_post_lights.py',[model],check)
