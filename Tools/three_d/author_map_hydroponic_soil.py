"""Shape the hydroponic soil bed around the original offset print."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_hydroponic_soil.yml'
RSI = 'Structures/Hydroponics/misc.rsi'


def soil(pool):
    pixels = np.asarray(Sources().frame(RSI,'soil'))
    y,x = np.indices((32,32))
    # The soil occupies the southern part of the cell, in line with its short
    # offset collider. Keep the original margin and deposit the crown inside it.
    radius = ((x-15.5)/16.5)**2 + ((y-24)/8.1)**2
    field = np.where(radius > .80,1,np.where(radius > .50,2,np.where(radius > .23,3,4)))
    parts = cable_relief(pool,'Soil',pixels,field,[
        ('Outer soil',.038),('Lower bank',.074),('Upper bank',.109),('Crown',.137)])
    verify_top_projection(pool,parts,pixels,'soil')
    return dict(type='cmu3DModel',id='CMU3DMapHydroponicSoil',label='Hydroponic soil bed',
                status='draft',sourcePrototypes=['hydroponicsSoil'],referencePrototype='hydroponicsSoil',
                referenceRsi=RSI,referenceState='soil',sourceDirections=1,sourceSpriteOffset='0,0',
                parts=parts,spriteStates={'soil':dict(frames=[dict(parts=parts)],delays=[1])},
                description='Mounded growing soil. See SOURCES_MAP_HYDROPONIC_SOIL.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('HydroponicSoil',41570,41579,check)
    model = soil(pool)
    pool.finish()
    export_batch(MODEL,'author_map_hydroponic_soil.py',[model],check)
