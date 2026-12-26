"""RMC vial at its original unfilled, open map appearance."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_open_vial.yml'
ID = 'CMU3DMapOpenVial'
RSI = '_RMC14/Objects/Chemistry/vials.rsi'


def author(check):
    pool = FixtureSurfaces('OpenVial',49798,53247,check,reuse_crops=True)
    image = Sources().frame(RSI,'vial')
    y,x = np.indices((32,32))
    field = np.select([y<10,y<13,y>=23,(x==13)|(x==18),(x==14)|(x==17)],[1,2,3,4,5],6)
    levels = [('Mouth',.015,.116),('Neck',.023,.109),('Rounded foot',.011,.141),
              ('Wall edge',.031,.114),('Shoulder',.009,.143),('Glass body',0,.158)]
    parts = []
    for i,(rect,key) in enumerate(rectangles(np.where(np.asarray(image)[:,:,3]>0,field,0))):
        label,low,high = levels[key-1]
        l,t,r,b = rect
        surface = pool.crop('Glass'+str(i),image,rect)
        parts.append(part(label,[(l-16)/32,(16-b)/32,low],[(r-16)/32,(16-t)/32,high],
                          '#FFFFFF',surface=surface,surfaceAxis='XY'))
    entry = dict(type='cmu3DModel',id=ID,label='Open empty vial',status='draft',
                 sourcePrototypes=['RMCVial'],referencePrototype='RMCVial',referenceRsi=RSI,
                 referenceState='vial',sourceDirections=1,sourceSpriteOffset='0,0',
                 sourceSpriteRotates=True,useEntityRotation=True,placement='surface',parts=parts,
                 spriteStates={'vial':dict(frames=[dict(parts=parts)],delays=[1])},
                 description='See SOURCES_MAP_OPEN_VIAL.md for the hidden fill and cap layers.')
    pool.finish()
    export_batch(MODEL,'author_map_open_vial.py',[entry],check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
