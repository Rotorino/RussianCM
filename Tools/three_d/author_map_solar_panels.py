"""Build the three mapped solar receivers, their collars, axle and rear harness."""
import argparse
import math

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_solar_panels.yml'
RSI = 'Structures/Power/Generation/solar_panel.rsi'
STATES = {'SolarPanel':'solar_panel_glass','SolarPanelPlasma':'solar_panel_plasma',
          'SolarPanelUranium':'solar_panel_uranium'}


def models(pool):
    source = Sources()
    y,x = np.indices((32,32))
    for proto,state in STATES.items():
        image = source.frame(RSI,state)
        pixels = np.array(image)
        visible = pixels[:,:,3] != 0
        assert np.all(pixels[visible,3] == 255)
        parts = []
        # The narrow support rail and its four collars extend past both sides
        # of the array. The head and harness sit above this lower structure.
        axle = (x>=14)&(x<18)&((y<11)|(y>=22))
        wire = (y<13)&(pixels[:,:,0]==190)&(pixels[:,:,1]==96)
        for label,mask,z in [('Axle collars',axle&((y==6)|(y==8)|(y==23)|(y==25)),.13),
                             ('Support axle',axle,.105),('Copper harness',wire,.36),
                             ('Rear housing',y<15,.34)]:
            mask = mask & visible
            visible &= ~mask
            for i,(rect,_) in enumerate(rectangles(mask)):
                ink = pool.crop(proto+label.replace(' ','')+str(i),image,rect)
                base = .295
                if label in ('Axle collars','Support axle'):
                    base = .124
                top = z if base==.295 else z+base
                parts.append(box(label,rect,base,top-.002,'#333638'))
                parts.append(box(label+' finish',rect,top-.002,top,'#FFFFFF',ink))
        angle = math.radians(24)
        for i,(rect,_) in enumerate(rectangles(visible)):
            l,t,r,b = rect
            cx,cy = ((l+r)/2-16)/32,(16-(t+b)/2)/32
            rise = math.tan(angle)
            top = .34 + (cy-1/32)*rise
            run,span = (b-t)/(32*math.cos(angle)),(r-l)/32
            center_y = cy + math.sin(angle)*.019
            center_z = top - math.cos(angle)*.019
            parts.append(part('Panel substrate',[cx-run/2,center_y-span/2,center_z-.017],
                              [cx+run/2,center_y+span/2,center_z+.017],'#272A2C',yaw=90,pitch=24))
            ink = pool.crop(proto+'Receiver'+str(i),image,rect)
            extent = (b-t)/64*rise
            parts.append(dict(box('Collector finish',rect,top-extent,top+extent,'#FFFFFF',ink),shape='WedgeY'))
        # The cable crosses under the bearing. Three feet beneath the housing
        # and lower substrate reach the deck outside the mapped HV cable runs.
        parts.append(box('Bearing', (15,12,17,17), .124, .30, '#36383A'))
        for rect,top in [((5,10,6,11),.30),((25,10,27,11),.30),((22,21,25,22),.24)]:
            parts.append(box('Mounting foot',rect,0,top,'#36383A'))
        yield dict(type='cmu3DModel',id='CMU3DMap'+proto,label=proto+' receiver',status='draft',
                   sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=RSI,referenceState=state,
                   sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Pivoted receiver, rear housing and axle. See SOURCES_MAP_SOLAR_PANELS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('SolarPanels',46250,46449,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_solar_panels.py',entries,check)
