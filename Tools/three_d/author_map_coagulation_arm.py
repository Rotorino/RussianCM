"""Source-matched four-armed flocculator with an elevated bearing and open paddles."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_coagulation_arm.yml'
RSI = '_RMC14/Structures/Filtration/96x96.rsi'
STATE = 'coagulation_arm'


def arm(pool):
    pixels = np.asarray(Sources().frame(RSI,STATE))
    height, width = pixels.shape[:2]
    y,x = np.indices((height,width))
    remaining = pixels[:,:,3] != 0
    # The cap is visibly offset toward the rear of the larger bearing.
    profiles = [
        ('Bearing cap', ((x-46.5)/10)**2 + ((y-41)/6.6)**2 <= 1, .87,.96),
        ('Bearing housing', ((x-46.5)/12.5)**2 + ((y-47)/14.5)**2 <= 1, .46,.87),
        ('Paddle rails', ((x < 37) | (x > 57)) & np.isin(y,[39,40,41,46,47,48,54,55]), .50,.65),
        ('Perforated paddles', (x < 37) | (x > 57), .41,.57),
        ('Longitudinal spars', ((x >= 40)&(x <= 43)) | ((x >= 51)&(x <= 54)), .49,.65),
        ('Crossbars', np.ones_like(remaining), .51,.60)]
    parts = [part('Bearing pedestal',[-.18,-.16,0],[.13,.18,.50],'#523C2D'),
             part('Bearing axle',[-.13,.13,.49],[.09,.27,.90],'#594332')]
    for label, mask, base, top in profiles:
        used = remaining & mask
        remaining &= ~used
        layer = Image.fromarray(np.where(used[:,:,None],pixels,0).astype(np.uint8))
        median = tuple(np.median(pixels[used,:3],axis=0).astype(int))
        def block(rect, bottom, z, name, color, **kwargs):
            l,t,r,b = rect
            return part(name,[(l-width/2)/32,(height/2-b)/32,bottom],
                        [(r-width/2)/32,(height/2-t)/32,z],color,**kwargs)
        for rect in alpha_rectangles(layer):
            parts.append(block(rect,base,top-.001,label,'#%02X%02X%02X'%median))
        rect = layer.getbbox()
        finish = pool.crop(label.replace(' ',''),layer,rect)
        parts.append(block(rect,top-.001,top,label+' finish','#FFFFFF',surface=finish,surfaceAxis='XY'))
    assert not remaining.any()
    verify_top_projection(pool,parts,pixels,STATE)
    prototype = 'RMCCoagulationArm'
    return dict(type='cmu3DModel',id='CMU3DMapCoagulationArm',label='Coagulation arm',status='draft',
                sourcePrototypes=[prototype],referencePrototype=prototype,referenceRsi=RSI,referenceState=STATE,
                sourceDirections=1,useEntityRotation=True,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                parts=parts,spriteStates={STATE:dict(frames=[dict(parts=parts)],delays=[1])},
                description='Filtration arm on an elevated bearing. See SOURCES_MAP_COAGULATION_ARM.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('CoagulationArm',41550,41569,check)
    model = arm(pool)
    pool.finish()
    export_batch(MODEL,'author_map_coagulation_arm.py',[model],check)
