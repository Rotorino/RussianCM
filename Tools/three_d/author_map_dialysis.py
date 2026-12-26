# CMU14 - saved fixture artwork and contact validation.
"""Dropped portable dialysis console and loose tubes, with the stock charge ladder."""
import argparse

from PIL import Image
import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_dialysis.yml'
ART = '_RMC14/Objects/Medical/portable_dialysis.rsi'
STATES = tuple('battery'+str(n) for n in (0,15,30,45,60,85,100))


def frame(source,state):
    image = source.frame(ART,'portadialysis')
    for layer in ('unhooked','battery0',state):
        image = Image.alpha_composite(image,source.frame(ART,layer))
    return image


def geometry(image):
    # Two molded runners under the case hold the flat shell clear of
    # table hardware. The loose hoses rest directly on the support.
    for left,right in ((-.225,-.14),(-.082,.164)):
        yield part('Case runner '+str(left),[left,-.15,0],[right,.322,.005],'#373531')
    for l,t,r,b,c in runs(image):
        if t>=23:
            label,top = 'Loose hose',.032
        elif l==15 and r==16 and t>=12 and b<=18:
            label,top = 'Cell indicator',.168
        elif l>=17 and r<=24 and t>=12 and b<=18:
            label,top = 'Status panel',.158
        elif l>=9 and r<=14 and t<19:
            label,top = 'Filter chamber',.172
        elif l==7 or r==26 or t==3 or b==23:
            label,top = 'Molded rim',.129
        else:
            label,top = 'Control housing',.172
        yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,0 if t>=23 else .005],
                   [(r-16)/32,(16-t)/32,top],'#%02X%02X%02X'%c[:3])


def author(check):
    source = Sources()
    poses = {state:dict(frames=[dict(parts=list(geometry(frame(source,state))))],delays=[1])
             for state in STATES}
    entry = dict(type='cmu3DModel', id='CMU3DMapDialysis', status='draft',
                 label='Portable dialysis console', sourcePrototypes=['RMCPortableDialysis'],
                 referencePrototype='RMCPortableDialysis',referenceRsi=ART,
                 referenceState='battery100',sourceDirections=1,useEntityRotation=True,
                 sourceSpriteOffset='0,0',sourceSpriteRotates=True,placement='surface',
                 description='See SOURCES_MAP_DIALYSIS.md for the loose tubing and battery layers.',
                 parts=poses['battery100']['frames'][0]['parts'],spriteStates=poses)
    export_batch(MODEL,'author_map_dialysis.py',[entry],check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
