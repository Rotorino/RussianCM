# CMU14 - saved fixture artwork and contact validation.
"""Dropped items with their original artwork and reversible cap layers."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_softcaps.yml'
PREFIX = 'CMU3DMapHeadwear'
CLOTHING = {
    'AU14CWPSCampaignHat': ('CMU14/Clothing/CWPS/hat.rsi', 'icon'),
    'AU14GlassesBiMexOrange': ('CMU14/Clothing/Glasses/orangebimex.rsi', 'icon'),
    'ClothingHeadHatBluesoft': ('Clothing/Head/Soft/bluesoft.rsi', 'icon'),
    'ClothingHeadHatBluesoftFlipped': ('Clothing/Head/Soft/bluesoft.rsi', 'icon'),
}


def geometry(image, owner, state):
    x0,y0,x1,y1 = image.getbbox()
    for l,t,r,b,color in runs(image):
        u = (l+r-2*x0)/(2*(x1-x0))
        v = (t+b-2*y0)/(2*(y1-y0))
        edge = abs(u-.5) > .32
        if owner == 'AU14CWPSCampaignHat':
            label = 'Brim' if v > .58 or edge else 'Crown'
            height = .035 if label == 'Brim' else .14 + .048 * (1-abs(2*u-1))
        elif owner == 'AU14GlassesBiMexOrange':
            label = 'Temple' if edge else 'Bridge' if abs(u-.5) < .08 else 'Lens'
            height = .038 if label == 'Temple' else .068 if label == 'Bridge' else .064 - .04 * abs(v-.5)
        else:
            along = 1-u if state == 'icon_flipped' else u
            lid = v > .61 and along < .72
            label = 'Visor' if lid else 'Crown'
            height = .042 if lid else .065 + .172 * max(0, 1-((along-.56)*2)**2-((v-.35)*2.2)**2)**.5

        yield part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height], '#%02X%02X%02X%02X'%color,
                   **({'singleSided':True} if color[3]<255 else {}))


def models():
    source=Sources()
    for owner,(art,state) in CLOTHING.items():
        states = ['icon']
        if owner.startswith('ClothingHeadHatBluesoft'):
            states.append('icon_flipped')
            if owner.endswith('Flipped'):
                state = 'icon_flipped'
        poses = {key: dict(frames=[dict(parts=list(geometry(source.frame(art,key),owner,key)))],
                           delays=[1]) for key in states}
        parts = poses[state]['frames'][0]['parts']
        yield dict(type='cmu3DModel',id=PREFIX+owner,status='draft',label=owner,
                   referencePrototype=owner,sourcePrototypes=[owner],referenceRsi=art,
                   referenceState=state,sourceDirections=1,sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   useEntityRotation=True,placement='surface',parts=parts,
                   spriteStates=poses,
                   description='See SOURCES_MAP_SOFTCAPS.md for the source item.')


def author(check):
    export_batch(MODEL,'author_map_softcaps.py',list(models()),check)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
