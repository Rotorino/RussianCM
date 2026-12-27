# CMU14 - saved fixture artwork and contact validation.
"""Transparent stock bottles with six interchangeable fill layers."""
import argparse
from math import sqrt
import build_models as bm
import solution_glass_states as sg
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL=bm.WORLD_SOURCE/'cmu_map_gardenbottles.yml'
ART='Objects/Specific/Chemistry/bottle.rsi'
PROFILES={'ChemistryBottleEZNutrient':'#664330', 'ChemistryBottleRobustHarvest':'#3E901C',
          'ChemistryBottleUnstableMutagen':'#00FF5F'}


def geometry(image, liquid):
    for x in range(11,19):
        for top,bottom,radius in ((12,13,2),(13,14,3),(14,16,2),(16,17,3),(17,22,4),(22,23,3)):
            for l,t,r,b,c in runs(image.crop((x,top,x+1,bottom)),x,top):
                depth=.6*sqrt(radius**2-(x-14.5)**2)/32
                left=-depth-.002 if liquid else -depth
                right=-depth-.001 if liquid else depth
                yield part(f'{"Fill" if liquid else "Glass"} {x}.{t}',[(l-16)/32,left,(23-b)/32],
                           [(r-16)/32,right,min(.336,(23-t)/32)],'#%02X%02X%02X%02X' % c,
                           **({'singleSided':True} if c[3]<255 else {}))


def author(check):
    src=Sources()
    states=['bottle-1',*[f'bottle-1-{i}' for i in range(1,7)]]
    layers=[dict(role='Fill' if i else 'Base',rsi=ART,state=state,
                 parts=list(geometry(src.frame(ART,state),i>0))) for i,state in enumerate(states)]
    entries=[]
    for owner,tint in PROFILES.items():
        default=[sg.pose('Base',ART,states[0]), sg.pose('Fill',ART,states[-1],True,tint)]
        model=dict(type='cmu3DModel',id='CMU3DMapGarden'+owner,label=owner,status='draft',
                   sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=ART,referenceState=states[0],
                   sourceDirections=1,useEntityRotation=True,placement='surface',
                   solutionAppearance=dict(layers=layers,defaultLayers=default),
                   description='See SOURCES_MAP_GARDENBOTTLES.md for stock glass and fill layers.')
        model['parts']=sg.compose_parts(model)
        entries.append(model)
    export_batch(MODEL,'author_map_gardenbottles.py',entries,check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
