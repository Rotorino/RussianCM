# CMU14 - saved fixture artwork and contact validation.
"""Stock medical bottle with independent fill and closure layers."""
import argparse

import build_models as bm
import solution_glass_states as sg
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_mindbottle.yml'
ART = sg.MEDICAL
OWNER = 'RMCBottleMindbreaker'
TINT = '#B31008'


def geometry(image, role):
    # Keep the shoulder and heel shallower than the centre of the bottle.
    for left, right, depth in ((10,12,.038),(12,19,.059),(19,21,.038)):
        for l,t,r,b,c in runs(image.crop((left,0,right,32)),left,0):
            front, back = -depth, depth
            if role == 'Fill':
                front, back = -depth-.002, -depth
            elif role == 'Overlay':
                rim = t == 6 or (t == 7 and l in (12,18)) or (t == 8 and l in (11,19))
                front, back = -depth-.003, depth if rim else -depth
            yield part(f'{role} {l}.{t}',[(l-16)/32,front,(25-b)/32],
                       [(r-16)/32,back,(25-t)/32],'#%02X%02X%02X%02X'%c)


def author(check):
    src = Sources()
    states = [('Base','bottle-1'),*(('Fill',f'bottle-1-{i}') for i in range(1,6)),('Overlay','lid_bottle-1')]
    layers = [dict(role=role,rsi=ART,state=state,parts=list(geometry(src.frame(ART,state),role)))
              for role,state in states]
    default = [sg.pose('Base',ART,'bottle-1'),sg.pose('Fill',ART,'bottle-1-5',True,TINT),
               sg.pose('Overlay',ART,'lid_bottle-1',False)]
    model = dict(type='cmu3DModel',id='CMU3DMapMedicalBottleMindbreaker',label=OWNER,status='draft',
                 sourcePrototypes=[OWNER],referencePrototype=OWNER,referenceRsi=ART,referenceState='bottle-1',
                 sourceDirections=1,useEntityRotation=True,placement='surface',
                 solutionAppearance=dict(layers=layers,defaultLayers=default),
                 description='See SOURCES_MAP_MINDBOTTLE.md for the base, fill and lid artwork.')
    model['parts'] = sg.compose_parts(model)
    export_batch(MODEL,'author_map_mindbottle.py',[model],check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
