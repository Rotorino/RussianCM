# CMU14
"""Station livestock carriers and hydroponics crates."""
import argparse
from copy import deepcopy

from PIL import Image

import build_models as bm
from author_map_steelbins import crate
from author_map_stockhides import relief
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_farmbins.yml'
PREFIX = 'CMU3DMapStorageCrate'
LIVESTOCK = 'Structures/Storage/Crates/livestock.rsi'


def carrier(image, opened):
    # The front door retracts inside the jambs. Only the central bedding
    # and lower grille recede to the rear in the open view.
    for label, rect, front, rear in (
        ('Hood',(0,0,32,11),-.36,.36),
        ('Left post',(0,11,6,29),-.36,.36),
        ('Right post',(25,11,32,29),-.36,.36),
        ('Sill',(0,29,32,32),-.36,.36),
        ('Left jamb',(6,11,9,29),-.374,.36),
        ('Right jamb',(22,11,25,29),-.374,.36),
        ('Interior' if opened else 'Door',(9,11,22,29),.31 if opened else -.37,.36 if opened else -.33)):
        crop = Image.new('RGBA',image.size)
        crop.paste(image.crop(rect),rect)
        for panel in relief(crop,.01,0):
            l,t,_ = panel['min']
            r,b,z = panel['max']
            # Leave a 0.1-tile recess beneath the pan for the floor grille.
            end = -.35 if label=='Sill' else rear
            bottom = -.01 if t==-.5 else (t+.5)*1.6
            yield part(label,[l,front-z,bottom],[r,end,(b+.5)*1.6],panel['color'])
    yield part('Floor pan',[-.40625,-.35,.1],[.375,.36,.15],'#452C18')
    yield part('Rear runner',[-.375,.35,-.01],[.34375,.36,.1],'#452C18')
    if not opened:
        yield part('Back wall',[-.21875,.31,.15],[.1875,.36,1.05],'#493E36')


class Panels:
    """Keep the steel crate panel layout, encoding the print as solid runs."""
    def __init__(self):
        self.images = {}

    def crop(self,name,image,rect):
        self.images[name] = image.crop(rect)
        return name

    def split(self,box,opened):
        if 'surface' not in box:
            if box['label'] in ('Floor pan','Exposed well floor','Recessed sill'):
                box['min'][2] = -.01
            yield box
            return
        if not opened and box['label']=='Interior back':
            return
        image = self.images[box['surface']]
        axis = 2 if box['surfaceAxis']=='XZ' else 1
        for l,t,r,b,c in runs(image):
            low,high = list(box['min']),list(box['max'])
            dx = (high[0]-low[0])/image.width
            dy = (high[axis]-low[axis])/image.height
            low[0],high[0] = low[0]+l*dx,low[0]+r*dx
            low[axis],high[axis] = high[axis]-b*dy,high[axis]-t*dy
            yield part(box['label'],low,high,'#%02X%02X%02X%02X'%c)


def seeds(secure):
    pool = Panels()
    family = 'Hydro_secure' if secure else 'Hydroponics'
    owner = 'CrateHydroponicsSeeds'+('Exotic' if secure else '')
    model = crate(pool,family,[owner])
    model['id'] = PREFIX+('ExoticSeeds' if secure else 'Seeds')
    model['label'] = 'Secure seed crate' if secure else 'Seed crate'
    poses = {}
    for state in (('locked','unlocked','open') if secure else ('closed','open')):
        original = model['spriteStates']['open' if state=='open' else 'closed']
        parts = [p for box in original['frames'][0]['parts'] for p in pool.split(box,state=='open')]
        if state in ('locked','unlocked'):
            lamp = Sources().frame(model['referenceRsi'],state)
            for l,t,r,b,color in runs(lamp):
                parts.append(part('Lock indicator',[(l-16)/32,-.441,(30-b)/16],
                                  [(r-16)/32,-.4375,(30-t)/16],'#%02X%02X%02X%02X'%color,unshaded=True,
                                  surface='CMU3DMapBottledfill4X15Y17',surfaceAxis='XZ'))
        poses[state] = dict(frames=[dict(parts=parts)],delays=[1])
    default = next(iter(poses))
    model.update(referenceState=default,spriteStates=poses,parts=deepcopy(poses[default]['frames'][0]['parts']),
                 description='See SOURCES_MAP_FARMBINS.md for lid and lock layers.')
    return model


def models():
    src = Sources()
    poses = {}
    for state in ('closed','open'):
        image = Image.alpha_composite(src.frame(LIVESTOCK,'base'),src.frame(LIVESTOCK,state))
        poses[state] = dict(frames=[dict(parts=list(carrier(image,state=='open')))],delays=[1])
    yield dict(type='cmu3DModel',id=PREFIX+'Livestock',label='Livestock carrier',status='draft',
               sourcePrototypes=['CrateNPCChicken','CMUCrateLivestockWeYu'],referencePrototype='CrateNPCChicken',
               referenceRsi=LIVESTOCK,referenceState='closed',sourceDirections=1,sourceSpriteOffset='0,0',
               parts=deepcopy(poses['closed']['frames'][0]['parts']),spriteStates=poses,
               description='See SOURCES_MAP_FARMBINS.md for door and grille layers.')
    yield seeds(False)
    yield seeds(True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_farmbins.py',list(models()),parser.parse_args().check)
