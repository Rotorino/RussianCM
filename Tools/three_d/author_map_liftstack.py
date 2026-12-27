# CMU14
"""Stack lifter, separating the rack from the moving cable and padded arms."""
import argparse

import numpy as np
from PIL import Image, ImageFilter

import build_models as bm
# CMU14 prior: from author_map_gym import FITNESS
from author_map_stockhides import relief
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

FITNESS = 'CMU14/Structures/Gym/fitness.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_liftstack.yml'
OWNER = 'CMUFitnessWeightLifter'
ID = 'CMU3DShipGymLifter'
REST = 'fitnesslifter'
ACTIVE = 'fitnesslifter2'
OVERLAY = 'fitnesslifter_rest'


def panels(pixels, zones):
    for l,t,r,b,name,front,back in zones:
        crop = np.zeros_like(pixels)
        crop[t:b,l:r] = pixels[t:b,l:r]
        for plate in relief(Image.fromarray(crop),.01,0):
            x1,y1,_ = plate['min']
            x2,y2,d = plate['max']
            yield part(name,[x1,front-d,(16+y1*32)/18],[x2,back,(16+y2*32)/18],plate['color'])


def chassis(pixels):
    zones = [(0,0,9,32,'Weight tower',-.12,.23),
             (9,0,23,18,'Upper cradle',.04,.26),
             (9,18,23,25,'Seat pad',-.34,.19),
             (9,25,23,32,'Seat support',-.09,.14),
             (23,0,32,32,'Plate holder',-.12,.18)]
    yield from panels(pixels,zones)
    # The side print foreshortens the pedestal and plate holder feet.
    # Continue their castings to floor level between source sample centers.
    for x in (2,7,15,25,29):
        center = (x-16)/32
        yield part('Base runner',[center-.012,-.24,0],[center+.012,.27,.12],'#403F40')


def moving(pixels):
    return list(panels(pixels,[(0,0,32,16,'Pull arms',-.23,.12),
                               (0,16,10,32,'Cable',-.16,.07),
                               (10,16,32,32,'Grip',-.26,.08)]))


def models():
    src = Sources()
    idle = src.frame(FITNESS,REST)
    meta = next(v for v in src.metadata[FITNESS]['states'] if v['name']==ACTIVE)
    delays = meta['delays'][0]
    images = [idle]+[src.frame(FITNESS,ACTIVE,frame=i) for i in range(len(delays))]
    # Include a one-pixel border so the dark edge travels with each arm.
    changed = np.any(np.diff(np.array(images),axis=0)!=0,axis=(0,3))
    move = np.asarray(Image.fromarray(changed.astype(np.uint8)*255).filter(ImageFilter.MaxFilter(3)))>0
    base = np.array(idle)
    base[move] = 0
    parts = list(chassis(base))
    overlays = []
    for image in images:
        layer = np.array(image)
        layer[~move] = 0
        assert np.array_equal(base+layer,np.array(image))
        overlays.append(dict(parts=moving(layer)))
    poses = {REST:dict(frames=[dict(parts=parts)],delays=[1]),
             OVERLAY:dict(frames=overlays[:1],delays=[1]),
             ACTIVE:dict(frames=overlays[1:],delays=delays)}
    yield dict(type='cmu3DModel',id=ID,label='Stack weight machine',status='draft',sourcePrototypes=[OWNER],
               referencePrototype=OWNER,referenceRsi=FITNESS,referenceState=REST,sourceDirections=1,
               sourceSpriteOffset='0,0',parts=parts,spriteStates=poses,
               description='Stack lifter, cradle and exercise motion. See SOURCES_MAP_LIFTSTACK.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    export_batch(MODEL,'author_map_liftstack.py',models(),parser.parse_args().check)
