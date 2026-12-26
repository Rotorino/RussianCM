"""Build the five alien-autopsy cryo tanks, including their original specimen frames."""
import argparse
import json

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_cryo_tanks.yml'
RSI = '_RMC14/Structures/alien_autopsy.rsi'
STATES = {'RMCAlienTankEmpty':'tank_empty', 'RMCAlienTankBroken':'tank_broken',
          'RMCAlienTankLarva':'tank_larva', 'RMCAlienTankParasite':'tank_hugger', 'RMCAlienTank':'tank_alien'}


def models(pool):
    source = Sources()
    empty = np.array(source.frame(RSI,'tank_empty'))
    meta = json.loads((bm.resource_file(RSI)/'meta.json').read_bytes())
    y,x = np.indices(empty.shape[:2])
    for proto,state in STATES.items():
        entry = next(e for e in meta['states'] if e['name']==state)
        delays, = entry.get('delays',[[1]])
        frames = []
        for i in range(len(delays)):
            image = source.frame(RSI,state,frame=i)
            pixels = np.array(image)
            profiles = [('Instrument base',y>=26,-.43,.375),('Lower pressure sill',y==25,-.395,.37),
                        ('Side columns',(x<=8)|(x>=24),-.30,.32),
                        ('Upper fittings',y<=1,-.28,.28)]
            # Localize each contained specimen to the area it occupies in this frame.
            if state not in ('tank_empty','tank_broken'):
                mask = (pixels!=empty).any(axis=2)
                profiles.append(('Specimen',mask,-.20,.12))
            if state=='tank_broken':
                profiles.append(('Fractured lining',(pixels!=empty).any(axis=2),-.19,-.13))
            for left in range(9,24,3):
                depth = .35 if left in (12,15,18) else .28
                profiles.append((f'Vessel section {left}',(x>=left)&(x<left+3),-depth,depth))
            parts = assembly(pool,image,proto+str(i),state,0,pixels_per_tile=20,profiles=profiles)
            frames.append(dict(parts=parts))
        yield dict(type='cmu3DModel',id='CMU3DMap'+proto,label=proto.removeprefix('RMC')+' cryo tank',
                   status='draft',sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=RSI,
                   referenceState=state,sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,
                   useEntityRotation=True,parts=frames[0]['parts'],spriteStates={state:dict(frames=frames,delays=delays)},
                   description='Instrument base, upright vessel and source specimen. See SOURCES_MAP_CRYO_TANKS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('CryoTanks',46050,46249,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_cryo_tanks.py',entries,check)
