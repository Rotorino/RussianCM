"""Automated medical dispensers with the two ordinary lit sprite layers."""
import argparse

import build_models as bm
from author_architecture_shop_cabinets import cabinet_parts
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_medvendors.yml'
RSI = '_RMC14/Structures/Machines/VendingMachines/med.rsi'
STATE = 'normal-unshaded'
OWNERS = ['CMVendorMedicalAllAccess','RMCVendorMedicalPVE']


class DisplayFrame:
    def __init__(self, pool, index):
        self.pool = pool
        self.textures = pool.textures
        self.prefix = 'Second' if index else ''

    def crop(self, name, image, rect):
        return self.pool.crop(self.prefix + name, image, rect)


def author(check):
    src = Sources()
    pool = FixtureSurfaces('MedVendors',36864,53247,check,reuse_crops=True)
    shell = src.frame(RSI,'off')
    display = next(s for s in src.metadata[RSI]['states'] if s['name']==STATE)
    assert display['delays'] == [[.5,.5]]
    frames = []
    for i in range(2):
        # The off and display layers share their art with the shop cabinet.
        # Unlike cash vendors these prototypes have no shader on the display.
        parts = cabinet_parts(DisplayFrame(pool,i),shell,src.frame(RSI,STATE,frame=i),'MedFrame'+str(i))
        for part in parts:
            part.pop('unshaded',None)
        frames.append(dict(parts=parts))
    model = dict(type='cmu3DModel',id='CMU3DMapMedicalDispenser',status='draft',label='Medical dispenser',
                 sourcePrototypes=OWNERS,referencePrototype=OWNERS[0],referenceRsi=RSI,referenceState=STATE,
                 sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                 parts=frames[0]['parts'],spriteStates={STATE:dict(frames=frames,delays=display['delays'][0])},
                 description='See SOURCES_MAP_MEDVENDORS.md for the cabinet and display layers.')
    pool.finish()
    export_batch(MODEL,'author_map_medvendors.py',[model],check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
