# CMU14 - saved fixture artwork and contact validation.
"""Stock portable work lights, including the fractured tube ends."""
import argparse
from copy import deepcopy
import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_floodlamps.yml'
ART = 'Objects/Misc/Lights/lights.rsi'
PROFILES = {'Floodlight': 'floodlight', 'FloodlightBroken': 'floodlight-broken'}


def geometry(source, state):
    image = source.frame(ART, state)
    for top, bottom, label, front, back in (
            (3,6,'Cap',-.076,.076), (6,24,'Body',-.055,.055),
            (24,26,'Collar',-.078,.078), (26,29,'Stand',-.09,.09),
            (29,30,'Foot',-.098,.098)):
        for left,right in ((0,14),(14,17),(17,32)):
            for l,t,r,b,c in runs(image.crop((left,top,right,bottom)),left,top):
                a,z,name=front,back,label
                if label=='Body' and left!=14:
                    a,z,name=-.036,.036,'Tube'
                if label=='Stand' and left!=14:
                    a,z=-.013,.134
                # Taper the outer toes by one third of a pixel. This retains
                # each front sample even where stands sit 10.5 pixels apart.
                x0 = (l-16)/32 + (1/96 if l==10 else 0)
                x1 = (r-16)/32 - (1/96 if r==21 else 0)
                yield part(f'{name} {l}.{t}',[x0,a,(30-b)/32],
                           [x1,z,(30-t)/32],'#%02X%02X%02X' % c[:3])


def author(check):
    source = Sources()
    models = []
    for owner, state in PROFILES.items():
        body = list(geometry(source,state))
        states = {state:dict(frames=[dict(parts=deepcopy(body))],delays=[1])}
        if owner=='Floodlight':
            on = deepcopy(body)
            for l,t,r,b,c in runs(source.frame(ART,'floodlight-on')):
                on.append(part(f'Lit tube {l}.{t}',[(l-16)/32,-.038,(30-b)/32],
                               [(r-16)/32,-.036,(30-t)/32],'#%02X%02X%02X' % c[:3],surface='CMU3DMapBottledfill4X15Y17',unshaded=True))
            states['floodlight-on']=dict(frames=[dict(parts=on)],delays=[1])
        models.append(dict(type='cmu3DModel',id='CMU3DMapWork'+owner,label=owner,status='draft',
            sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=ART,referenceState=state,
            sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
            parts=body,spriteStates=states,
            description='See SOURCES_MAP_FLOODLAMPS.md for the pole and stock light overlay.'))
    export_batch(MODEL,'author_map_floodlamps.py',models,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
