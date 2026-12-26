"""CMU outlet injector, including the independently lit status strip and buried pipe."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_map_powerpacks import WHITE
from author_map_unary_vents import DIRECTIONS, PIPE
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

MODEL = bm.WORLD_SOURCE / 'cmu_map_outlets.yml'
ART = 'Structures/Piping/Atmospherics/outletinjector.rsi'
OWNER = 'CMUOutletInjector'
LIGHTS = {'injector': '#5EFF5E', 'injector-off': '#990000'}


def casting(image, pipe=False):
    for l,t,r,b,c in runs(image):
        if pipe:
            crown = 14 <= l < r <= 17 or 14 <= t < b <= 17
            name, top = 'Connector', .056 if crown else .041
        elif 11 <= l < r <= 20 and 11 <= t < b <= 20:
            name, top = 'Outlet well', .061
        elif max(c[:3]) < 64:
            name, top = 'Foot', .066
        else:
            name, top = 'Rim', .084
        yield part(f'{name} {l}.{t}', [(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,top], '#%02X%02X%02X' % c[:3])


def models():
    src = Sources()
    ids = ['CMU3DMapUnaryVentOutlet'+v for v in DIRECTIONS]
    for d, direction in enumerate(DIRECTIONS):
        face = src.frame(ART,'injector',d)
        light = src.frame(ART,'injector-unshaded',d)
        poses = {}
        for state,tint in LIGHTS.items():
            parts = list(casting(face))
            lit = bm.stock_sprite_modulation(light, bm.rgba(tint))
            for l,t,r,b,c in runs(lit):
                strip = part('Status strip', [(l-16)/32,(16-b)/32,.084],
                             [(r-16)/32,(16-t)/32,.087], '#%02X%02X%02X' % c[:3])
                strip.update(surface=WHITE, surfaceAxis='XY', unshaded=True)
                parts.append(strip)
            poses[state] = dict(frames=[dict(parts=parts)],delays=[1])
        common = dict(type='cmu3DModel',status='draft',referencePrototype=OWNER,sourceDirections=4,
                      referenceDirection=d,description='See SOURCES_MAP_OUTLETS.md.')
        yield dict(**common,id=ids[d],label='Outlet injector '+direction,
                   sourcePrototypes=[OWNER] if not d else [],referenceRsi=ART,referenceState='injector',
                   directionalModels=ids,useEntityRotation=True,yawOffset=RSI_YAW_OFFSET[d],
                   sourceSpriteRotates=True,sourceSpriteOffset='0,0',
                   parts=poses['injector']['frames'][0]['parts'],spriteStates=poses)
        pipe = np.array(src.frame(PIPE,'pipeUnaryConnectors',d))
        pipe[np.asarray(face)[:,:,3]!=0] = 0
        yield dict(**common,id='CMU3DMapAirScrubberOutletDir'+str(d),label='Outlet connector '+direction,
                   sourcePrototypes=[],referenceRsi=PIPE,referenceState='pipeUnaryConnectors',
                   parts=list(casting(Image.fromarray(pipe),True)))


def author(check):
    export_batch(MODEL, 'author_map_outlets.py', list(models()), check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
