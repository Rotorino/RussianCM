"""Reconstruct the two mapped pizza cartons from the stock storage layers."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_pizza_cartons.yml'
FAMILIES = {
    'pizza_box': ['RMCBoxPizza', 'RMCBoxPizzaMargherita', 'RMCBoxPizzaMeat',
                  'RMCBoxPizzaMushroom','RMCBoxPizzaVegetable'],
    'pizza_galaxy_box': ['RMCBoxPizzaGalaxy','RMCBoxPizzaGalaxyMushroom'],
}


def models(pool):
    source = Sources()
    y,x = np.indices((32,32))
    for folder,prototypes in FAMILIES.items():
        rsi = '_RMC14/Objects/Storage/'+folder+'.rsi'
        states = {}
        for state in ('pizzabox1','pizzabox_open'):
            base = source.frame(rsi,'pizzabox1')
            image = source.frame(rsi,state)
            pixels = np.asarray(Image.alpha_composite(base,image))
            assert np.array_equal(pixels,np.asarray(image))
            if state=='pizzabox1':
                sections = [('Printed lid',.105),('Lid seam',.098),('Folded front',.084),('Pull tab',.09)]
                field = np.select([(y>=28)&(x>=15)&(x<=17),y>=28,y==27],[4,3,2],default=1)
            else:
                sections = [('Unfolded lid',.025),('Rear fold',.048),('Carton rim',.088),
                            ('Tray floor',.018),('Pull tab',.058)]
                field = np.select([y<15,y<=16,(y>=29)&(x>=15)&(x<=17),
                                   (x>=3)&(x<=29)&(y<29)],[1,2,5,4],default=3)
            parts = cable_relief(pool,prototypes[0]+('Open' if state=='pizzabox_open' else 'Closed'),pixels,field,sections)
            verify_top_projection(pool,parts,pixels,folder+' '+state)
            states[state] = dict(frames=[dict(parts=parts)],delays=[1])
        yield dict(type='cmu3DModel',id='CMU3DMap'+prototypes[0],label=folder.replace('_',' '),
                   sourcePrototypes=prototypes,referencePrototype=prototypes[0],status='draft',
                   referenceRsi=rsi,referenceState='pizzabox1',sourceDirections=1,
                   sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   placement='surface',parts=states['pizzabox1']['frames'][0]['parts'],spriteStates=states,
                   description='Storage-layer pizza carton. See SOURCES_MAP_PIZZA_CARTONS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('PizzaCartons',47300,47399,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_pizza_cartons.py',entries,check)
