"""Build the mapped loader fuel bundle and mixed-light supply carton."""
import argparse
import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_cargo_props.yml'
FUEL = 'RMCOrbitalCannonFuel'
CARTON = 'RMCBoxLightsMixed'


def models(pool):
    source = Sources()
    y,x = np.indices((32,32))
    for proto,rsi,state in [(FUEL,'_RMC14/Structures/almayer_props.rsi','ob_fuel'),
                            (CARTON,'_RMC14/Objects/Storage/boxes.rsi','lightmixed')]:
        image = source.frame(rsi,state)
        if proto==FUEL:
            pixels = np.asarray(image)
            radius = abs(y+.5-16.5)
            field = np.select([radius<3,radius<6,radius<8],[1,2,3],default=4)
            bands = ((x>=5)&(x<9))|((x>=22)&(x<26))
            field[bands] += 4
            heights = [.48,.44,.377,.30]
            names = ['Crown','Shoulder','Flank','Lower turn']
            sections = [(name,height) for name,height in zip(names,heights)]
            sections.extend(('Collar '+name,height+.028) for name,height in zip(names,heights))
            parts = cable_relief(pool,'Fuel',pixels,field,sections)
            for part in parts:
                if not part.get('surface'):
                    # Turn the lower half back underneath the barrel. The two
                    # encircling bands reach the floor at their central crowns.
                    part['min'][2] = max(0,.508-(part['max'][2]+.001))
            verify_top_projection(pool,parts,pixels,proto)
        else:
            profiles = [('Folded lid',y<15,-.14,.15),('Carton seam',y==15,-.148,.15),
                        ('Bottom fold',y>=23,-.146,.15),('Printed carton',y>=0,-.14,.15)]
            parts = assembly(pool,image,'MixedLight','lightmixed',0,profiles=profiles,pixels_per_tile=32)
        yield dict(type='cmu3DModel',id='CMU3DMap'+proto,label='Solid fuel' if proto==FUEL else 'Mixed light box',
                   status='draft',sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=rsi,referenceState=state,
                   sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   placement='surface',parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Source-painted cargo. See SOURCES_MAP_CARGO_PROPS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('CargoProps',46900,46999,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_cargo_props.py',entries,check)
