"""Compose the MV cable's yellow insulation and separate orange stripe layer."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

RSI = 'Structures/Power/Cables/mv_cable.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_mv_cable.yml'


def cable(pool):
    source = Sources()
    poses = {}
    for mask in range(16):
        state = f'mvcable_{mask}'
        jacket = np.array(source.frame(RSI,state))
        jacket[:,:,2] = 0
        stripe = source.frame(RSI,f'mvstripes_{mask}')
        image = Image.alpha_composite(Image.fromarray(jacket),stripe)
        pixels = np.asarray(image)
        # Both prints use two shades. The darker pixels continue around the
        # outside of elbows, while the lighter bands cross the jacket crown.
        striped = np.asarray(stripe)[:,:,3] != 0
        field = np.where(striped,np.where(pixels[:,:,0] < 200,3,4),np.where(jacket[:,:,0]<200,1,2))
        parts = cable_relief(pool,'Mask'+str(mask),pixels,field,
                             [('Jacket edge',.025),('Jacket crown',.045),('Stripe edge',.026),('Stripe crown',.046)])
        verify_top_projection(pool, parts, pixels, state)
        poses[state] = dict(frames=[dict(parts=parts)],delays=[1])
    return dict(type='cmu3DModel',id='CMU3DMapMVCable',label='Medium voltage power cable',status='draft',
                sourcePrototypes=['CableMV','CableMVUncuttable'],referencePrototype='CableMV',referenceRsi=RSI,
                referenceState='mvcable_0',sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,
                useEntityRotation=True,parts=poses['mvcable_0']['frames'][0]['parts'],spriteStates=poses,
                description='Source jacket and stripe composition. See SOURCES_MAP_MV_CABLE.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('MVCable',40650,40719,check)
    model=cable(pool)
    pool.finish()
    export_batch(MODEL,'author_map_mv_cable.py',[model],check)
