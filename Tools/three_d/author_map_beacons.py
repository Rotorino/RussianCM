"""Station beacons with mounting ears, indicator, housing and aerial."""
import argparse

import numpy as np
from PIL import Image
from author_loose_tools import box

import build_models as bm
from author_redux_coverage import Sources
from beacon_states import OWNERS, RSI
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_beacons.yml'


def author(check):
    pool = FixtureSurfaces('Beacons',36864,53247,check,reuse_crops=True)
    src = Sources()
    states = {}
    y,x = np.indices((32,32))
    field = np.select([(x==20)&(y<17), (x<11)|(x>19), y>=19, (x==17)&(y>=16)&(y<=17),
                       (x>=12)&(x<=14)&(y>=16)&(y<=17)], [1,2,3,4,5], 6)
    levels = [('Aerial',.064), ('Mounting lug',.042), ('Plinth',.069),
              ('Indicator',.123), ('Controls',.117), ('Housing',.103)]
    for state,delays in [('icon',[1]),('blink',[2,.1])]:
        frames = []
        for i in range(len(delays)):
            pixels = np.asarray(src.frame(RSI,state,frame=i))
            body = pixels.copy()
            glow = (pixels[:,:,3]>0)&(pixels[:,:,3]<255)
            body[glow] = 0
            parts = cable_relief(pool,state.title()+str(i),body,field,levels)
            if glow.any():
                # The translucent aerial pulse extends beyond the housing without a solid backing.
                light = np.zeros_like(pixels)
                light[glow] = pixels[glow]
                image = Image.fromarray(light)
                rect = image.getbbox()
                surface = pool.crop('AerialPulse',image,rect)
                parts.append(box('Aerial pulse',rect,.064,.065,'#FFFFFF',surface))
            verify_top_projection(pool,parts,pixels,state)
            frames.append(dict(parts=parts))
        states[state] = dict(frames=frames,delays=delays)
    model = dict(type='cmu3DModel',id='CMU3DMapStationBeacon',label='Station beacon',status='draft',
                 sourcePrototypes=sorted(OWNERS),referencePrototype='DefaultStationBeaconUnanchored',
                 referenceRsi=RSI,referenceState='icon',sourceDirections=1,sourceSpriteOffset='0,0',
                 sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                 parts=states['icon']['frames'][0]['parts'],spriteStates=states,
                 description='See SOURCES_MAP_BEACONS.md for station beacon sources.')
    pool.finish()
    export_batch(MODEL,'author_map_beacons.py',[model],check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
