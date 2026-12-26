# CMU14 - saved fixture artwork and contact validation.
"""Damaged mobile crane, using verified identical colony profile art."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_colony_vehicles import MODEL as ORIGINAL, RSI, DIRECTIONS, Sources
from inventory import load_yaml
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_mobilecrane.yml'
ART = 'CMU14/Structures/vehicles/boxvvanwhite.rsi'
OWNER = 'AU14PropVehicleDamagedCrane'
STATE = 'crane_damaged'


def models():
    library = {m['id']:m for m in load_yaml(ORIGINAL.read_bytes())}
    source = Sources()
    ids = ['CMU3DMapMobileCraneDamaged'+direction for direction in DIRECTIONS]
    for index,direction in enumerate(DIRECTIONS):
        original = library['CMU3DMapVehicleCargoCraneDestroyed'+direction]
        assert original['referenceState']==STATE and original['referenceRsi']==RSI
        assert source.frame(ART,STATE,index).tobytes()==source.frame(RSI,STATE,index).tobytes()
        parts = deepcopy(original['parts'])
        for part in parts:
            for key in ('min','max'):
                x,y,z = map(float,part[key].split(','))
                part[key] = [round(.5+x,6),y,z]
        yield dict(type='cmu3DModel',id=ids[index],label='Damaged mobile crane '+direction,status='draft',
                   sourcePrototypes=[OWNER] if index==0 else [],referencePrototype=OWNER,referenceRsi=ART,
                   referenceState=STATE,referenceDirection=index,sourceDirections=4,sourceSpriteOffset='0.5,0.5',
                   directionalModels=ids,yawOffset=original['yawOffset'],parts=parts,
                   spriteStates={STATE:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='See SOURCES_MAP_MOBILECRANE.md for reused profile details.')


def author(check):
    export_batch(MODEL,'author_map_mobilecrane.py',list(models()),check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
