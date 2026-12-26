"""Author the 16 source connectivity masks of the orange HV cable."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief

RSI = 'Structures/Power/Cables/hv_cable.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_hv_cable.yml'


def cable(pool):
    source = Sources()
    states = {}
    for mask in range(16):
        state = f'hvcable_{mask}'
        image = source.frame(RSI, state)
        pixels = np.asarray(image)
        red, green = pixels[:,:,0].astype(int), pixels[:,:,1].astype(int)
        orange = red-green > 50
        # The source's five jacket shades describe the rounded cross section,
        # including each elbow. Retaining those contours preserves curved runs.
        field = np.where(orange, np.where(red < 175,1,np.where(red < 198,2,3)), 4)
        parts = cable_relief(pool, 'Mask'+str(mask), pixels, field,
                             (('Jacket edge',.048),('Jacket side',.083),('Jacket crown',.104),('Metal fitting',.121)))
        states[state] = dict(frames=[dict(parts=parts)],delays=[1])
    return dict(type='cmu3DModel', id='CMU3DMapHVCable', label='High voltage power cable', status='draft',
                sourcePrototypes=['CableHV','CableHVUncuttable'], referencePrototype='CableHV', referenceRsi=RSI,
                referenceState='hvcable_0', sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=True,
                useEntityRotation=True, parts=states['hvcable_0']['frames'][0]['parts'],spriteStates=states,
                description='Insulated cable bends, fittings and joints. See SOURCES_MAP_HV_CABLE.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('HVCable',39820,39919,check)
    model=cable(pool)
    pool.finish()
    export_batch(MODEL,'author_map_hv_cable.py',[model],check)
