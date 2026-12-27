"""Fixed floor tanks with the original liquid gauges and no sprite rotation."""
import argparse
import numpy as np
import build_models as bm
import solution_glass_states as sg
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_watertanks.yml'
RSI = sg.TANK_RSI


def author(check):
    source = Sources()
    pool = FixtureSurfaces('WaterTanks', 36864, 53247, check, reuse_crops=True)
    entries = []
    y,x = np.indices((32,32))
    for owner,(base,prefix,count) in sg.TANKS.items():
        image = source.frame(RSI,base)
        if owner == 'WaterCooler':
            profiles = [('Jug',y < 9,-.16,.16),('Tap',x < 10,-.13,.09),
                        ('Drip tray',y == 21,-.23,.19),('Pedestal',x >= 10,-.19,.19)]
        else:
            deck = 14
            profiles = [('Left caster',(y >= 29)&(x < 16),-.18,.18),
                        ('Right caster',y >= 29,-.18,.18),
                        ('Reservoir',(y < deck)&(x < 16),-.20,.20),
                        ('Pump',y < deck,-.15,.18),('Bumper',(y < deck+5)|(y >= 26),-.26,.26),
                        ('Chassis',y >= deck,-.235,.235)]
        shell = assembly(pool,image,owner,base,0,profiles=profiles,pixels_per_tile=32)
        layers = [dict(role='Base',rsi=RSI,state=base,parts=shell)]
        bottom = image.getbbox()[3]
        for i in range(1,count+1):
            state = prefix+str(i)
            fill = source.frame(RSI,state)
            l,t,r,b = fill.getbbox()
            surface = pool.crop(owner+'Fill'+str(i),fill,(l,t,r,b))
            front = -.234 if owner == 'WaterCooler' else -.264
            parts = [part('Water level',[(l-16)/32,front,(bottom-b)/32],
                          [(r-16)/32,front+.002,(bottom-t)/32],'#FFFFFF',surface=surface,surfaceAxis='XZ')]
            layers.append(dict(role='Fill',rsi=RSI,state=state,parts=parts))
        default = [sg.pose('Base',RSI,base),sg.pose('Fill',RSI,prefix+'1',False)]
        model = dict(type='cmu3DModel',id='CMU3DMapWaterTank'+owner,label=owner,status='draft',
                     sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=RSI,referenceState=base,
                     sourceDirections=1,useEntityRotation=False,placement='floor',
                     solutionAppearance=dict(layers=layers,defaultLayers=default),
                     description='See SOURCES_MAP_WATERTANKS.md for housing and liquid sources.')
        model['parts'] = sg.compose_parts(model)
        entries.append(model)
    pool.finish()
    export_batch(MODEL,'author_map_watertanks.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
