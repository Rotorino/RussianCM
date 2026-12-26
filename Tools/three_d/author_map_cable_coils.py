"""Source-specific loose cable coils in the three StackSystem count bands."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief

MODEL = bm.WORLD_SOURCE / 'cmu_map_cable_coils.yml'
RSI = 'Objects/Tools/cable-coils.rsi'
# CableApcStack already has the canonical Redux binding.
FAMILIES = {
    'lv': ['CMUCableThinLVStack','CMUCableThinLVStack1','CMUCableThinLVStack10','CMUCableThinLVStack20',
           'CableApcStack1','CableApcStack10'],
    'mv': ['CableMVStack','CableMVStack1','CableMVStack10','CMUCableThinMVStack','CMUCableThinMVStack1'],
    'hv': ['CableHVStack','CableHVStack1','CableHVStack10','CMUCableThinHVStack','CMUCableThinHVStack1'],
}


def coils(pool):
    sources = Sources()
    for voltage,refs in FAMILIES.items():
        states = {}
        for count in (10,20,30):
            state = f'coil{voltage}-{count}'
            pixels = np.asarray(sources.frame(RSI,state))
            red,green,blue = pixels[:,:,:3].astype(int).transpose(2,0,1)
            if voltage == 'lv':
                surface = np.where(green<85,1,np.where(green<108,2,3))
                heights = (.018,.033,.047)
            elif voltage == 'mv':
                # Paired colors wrap around the same jacket. Use the bright
                # ridge of each color for the crown of the bend.
                highlight = np.where(blue>20,red,green)
                surface = np.where(highlight<150,1,np.where(highlight<200,2,3))
                heights = (.024,.047,.066)
            else:
                surface = np.where(red-green<9,4,np.where(red<118,1,np.where(red<148,2,3)))
                heights = (.028,.062,.091)
            sections = list(zip(('Insulation edge','Jacket side','Jacket crown'),heights))
            if voltage == 'hv':
                sections.append(('Cable tie',.099))
            parts = cable_relief(pool,voltage.upper()+str(count),pixels,surface,sections)
            states[state] = dict(frames=[dict(parts=parts)],delays=[1])
        full = f'coil{voltage}-30'
        yield dict(type='cmu3DModel',id='CMU3DMapCableCoil'+voltage.upper(),label=voltage.upper()+' cable coil',
                   status='draft',sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=RSI,referenceState=full,
                   sourceSpriteRotates=True,sourceSpriteOffset='0,0',sourceDirections=1,useEntityRotation=True,
                   placement='surface',parts=states[full]['frames'][0]['parts'],spriteStates=states,
                   description='Curved jacket and source-count-dependent coil. See SOURCES_MAP_CABLE_COILS.md.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('CableCoils',39920,39979,check)
    models=list(coils(pool))
    pool.finish()
    export_batch(MODEL,'author_map_cable_coils.py',models,check)
