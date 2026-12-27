"""Loose telephone receiver with its printed mouthpiece, earpiece, grip and curled lead."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL=bm.WORLD_SOURCE/'cmu_map_phone_handset.yml'
RSI='_RMC14/Objects/phone.rsi'


def receiver(pool):
    pixels=np.asarray(Sources().frame(RSI,'rpb_phone'))
    y,x=np.indices((32,32))
    field=np.ones((32,32),int)
    field[(y<14)&(x<16)]=2
    field[(y>=18)&(y<=22)&(x<16)]=3
    field[y>22]=4
    field[(y==22)&(x>=16)]=4
    sections=[('Curved grip',.085),('Earpiece',.122),('Mouthpiece',.113),('Curled lead',.026)]
    parts=cable_relief(pool,'Receiver',pixels,field,sections)
    verify_top_projection(pool,parts,pixels,'telephone receiver')
    return dict(type='cmu3DModel',id='CMU3DMapLooseTelephone',label='Telephone receiver',status='draft',
                sourcePrototypes=['RMCTelephone'],referencePrototype='RMCTelephone',referenceRsi=RSI,
                referenceState='rpb_phone',sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                useEntityRotation=True,placement='surface',parts=parts,
                spriteStates={'rpb_phone':dict(frames=[dict(parts=parts)],delays=[1])},
                description='Loose telephone receiver with curled lead. See SOURCES_MAP_PHONE_HANDSET.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('PhoneHandset',42380,42389,check)
    model=receiver(pool)
    pool.finish()
    export_batch(MODEL,'author_map_phone_handset.py',[model],check)
