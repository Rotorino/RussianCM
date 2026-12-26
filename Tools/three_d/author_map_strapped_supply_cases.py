"""Reconstruct the lid, front, fasteners and bands of the secure supply crate."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces
from planet_placed_glb_check import placed_meshes

ID = 'CMU3DStrappedCargoCase'
RSI = '_RMC14/Structures/Storage/Crates/securecrate.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_strapped_supply_cases.yml'
REFS = ['RMCSecureCaseStrapped', 'RMCCrateBottledWaterX50', 'RMCCrateFlares200', 'RMCCrateFloodlightX4',
        'RMCCrateGeneratorPACMAN', 'RMCCratePlasteel60', 'RMCCratePowerLoaderBlue', 'RMCCratePowerLoaderGreen',
        'RMCCratePowerLoaderYellow', 'RMCCrateSandbags100', 'RMCCrateTablesAndRacks', 'CMUSecureCaseStrappedHESCO',
        'RMCSecureCaseStrappedFlare', 'RMCSecureCaseStrappedMRE', 'RMCSecureCaseStrappedMetal',
        'RMCSecureCaseStrappedSandbag', 'RMCSecureCaseStrappedTripod', 'RMCSecureCaseStrappedTSEMRE',
        'RMCSecureCaseStrappedWater']
FRONT, BACK, HEIGHT = -.34, .34, .82


def depth(row):
    return FRONT + (15-row)*(BACK-FRONT)/13


def height(row):
    return (30-row)*HEIGHT/15


def source_projection(root, trace):
    y,x = np.indices((32,32))
    # The original sprite depicts 13 rows of lid depth and 15 rows of front height.
    depth_scale = 13/(32*(BACK-FRONT))
    transformed = {**root,'scale':[1,15/(32*HEIGHT),depth_scale]}
    probes = np.column_stack(((x.ravel()-15.5)/32, (y.ravel()+.5-30)/32 - FRONT*depth_scale))
    return trace(transformed,probes,highest=True,oblique=True,srgb_factors=True)[1].reshape(32,32,4)


def assembly(source, pool, state):
    image = source.frame(RSI,state)
    ink = np.asarray(image)
    y,x = np.indices(ink.shape[:2])
    gold = (ink[:,:,0].astype(int)-ink[:,:,2] > 80) & (ink[:,:,1] > ink[:,:,2])
    # Retain the bevel on the two rear lid corners in the solid footprint.
    pieces = [part('Case body', [-.375,FRONT+.012,0], [.375,depth(3),HEIGHT-.016], '#959595'),
              part('Beveled rear panel', [-.34375,depth(3),0], [.34375,BACK,HEIGHT-.016], '#6A5C57')]
    for lid in (True,False):
        active = (ink[:,:,3] != 0) & ((y < 15) if lid else (y >= 15))
        field = np.where(active,1,0)
        field[active & gold] = 2
        if state == 'base':
            buckle = ((y == 6) | (y == 7)) & ((x == 16) | (x == 17)) if lid else (
                ((y == 16) | (y == 17)) & ((x == 10) | (x == 11)))
            field[active & buckle] = 3
        for i, ((l,t,r,b), group) in enumerate(rectangles(field)):
            label = ('Lid panel' if lid else 'Front panel', 'Retaining band', 'Buckle')[group-1]
            face = 'Lid' if lid else 'Front'
            surface = pool.crop(state.replace('_','') + face + str(i), image, (l,t,r,b))
            relief = (0,.004,.010)[group-1]
            if lid:
                low,high = [(l-16)/32,depth(b),HEIGHT-.016],[(r-16)/32,depth(t),HEIGHT+relief]
            else:
                low,high = [(l-16)/32,FRONT-relief,height(b)],[(r-16)/32,FRONT+.012,height(t)]
            pieces.append(part(label,low,high,'#FFFFFF',surface=surface,surfaceAxis='XY' if lid else 'XZ'))
    if state == 'base':
        for sign in (-1,1):
            low,high = sorted([sign*.375,sign*.378])
            for row in (19,24):
                pieces.append(part('Side retaining band',[low,FRONT,height(row+1)],[high,depth(3),height(row)],'#816616'))
            for row in (6,11):
                pieces.append(part('Lid band return',[low,depth(row+1),height(19)],[high,depth(row),HEIGHT+.003],'#AA861F'))
        for column in (11,20):
            pieces.append(part('Rear retaining band',[(column-16)/32,BACK-.002,0],[(column-15)/32,BACK+.003,HEIGHT+.003],'#816616'))
    return pieces


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    source = Sources()
    pool = FixtureSurfaces('StrappedCargo', 51500, 52099, check, reuse_crops=True)
    poses = {state:dict(frames=[dict(parts=assembly(source,pool,state))],delays=[1])
             for state in ('base','base_unstrapped')}
    pool.finish()
    model = dict(type='cmu3DModel',id=ID,label='Strapped supply case',status='draft',sourcePrototypes=REFS,
                 referencePrototype=REFS[0],referenceRsi=RSI,referenceState='base',sourceDirections=1,
                 sourceSpriteOffset='0,0',placement='floor',parts=poses['base']['frames'][0]['parts'],
                 spriteStates=poses,description='See SOURCES_MAP_STRAPPED_SUPPLY_CASES.md.')
    export_batch(MODEL,'author_map_strapped_supply_cases.py',[model],check)
    for state in poses:
        roots, trace = placed_meshes(FIXTURE_OUTPUT / (ID+'.glb'),standalone=True,scene_name=state)
        expected = np.asarray(source.frame(RSI,state))
        actual = source_projection(roots[None],trace)
        assert np.array_equal(actual,expected), (state,np.argwhere((actual!=expected).any(axis=2)).tolist())
        print(state,int((expected[:,:,3]>0).sum()),'painted pixels matched')
