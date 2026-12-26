"""Model the disposable water cup and its three original liquid marks."""
import argparse
import math

import build_models as bm
import solution_glass_states as glasses
from author_loose_headgear import part
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_paper_cup.yml'
PROTOTYPE = 'RMCPaperCup'


def cup(pool):
    source = Sources()
    layers = []
    for level in range(4):
        role = 'Fill' if level else 'Base'
        state = f'icon-{level}'
        image = source.frame(glasses.PAPER, state)
        parts = []
        for x in range(12,20):
            # The far side of the rim and the printed front lip bound an open mouth.
            radius = .115*math.sqrt(1-((x+.5-16)/4)**2)
            bands = [(9,12,radius-.006,radius), (12,18,-radius,-radius+.006),
                     (18,21,-.82*radius,-.82*radius+.006)]
            if level:
                bands = [(9,12,-radius*.6,radius*.6)]
            for start,end,near,far in bands:
                strip = image.crop((x,start,x+1,end))
                if not (occupied := strip.getbbox()):
                    continue
                top,bottom = start+occupied[1],start+occupied[3]
                rect = (x,top,x+1,bottom)
                ink = pool.crop(f'{role}{level}X{x}Row{top}',image,rect)
                size = (1/64,(far-near)/2,(bottom-top)/64)
                parts.append(part(role+' source finish',((x-15.5)/32,(near+far)/2,(42-top-bottom)/64),
                                  size,'#FFFFFF',surface=ink,surfaceAxis='XZ'))
                if level==0 and start>=12:
                    parts.append(part('Folded rear paper',((x-15.5)/32,-(near+far)/2,(42-top-bottom)/64),
                                      size,'#8E959B'))
        if not level:
            parts.append(part('Pressed paper base',(0,0,.01),(.085,.080,.01),'#878E94','CylinderZ'))
        layers.append(dict(role=role,rsi=glasses.PAPER,state=state,parts=parts))
    model = dict(type='cmu3DModel',id='CMU3DMapPaperCup',label='Disposable paper cup',status='draft',
                 sourcePrototypes=[PROTOTYPE],referencePrototype=PROTOTYPE,referenceRsi=glasses.PAPER,
                 referenceState='icon-0',sourceDirections=1,useEntityRotation=True,placement='surface',
                 solutionAppearance=dict(layers=layers,defaultLayers=[glasses.pose('Base',glasses.PAPER,'icon-0'),
                     glasses.pose('Fill',glasses.PAPER,'icon-3',False)]),
                 description='Pressed base, curved paper wall, open rim and liquid marks. See SOURCES_MAP_PAPER_CUP.md.')
    model['parts'] = glasses.compose_parts(model)
    return model


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('PaperCup',46700,46799,check)
    model = cup(pool)
    pool.finish()
    export_batch(MODEL,'author_map_paper_cup.py',[model],check)
