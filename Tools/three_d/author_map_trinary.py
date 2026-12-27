"""Trinary floor machinery. Powered inlays share the stock four-frame clock."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_outlets import casting
from author_map_tills import runs
from author_map_unary_vents import DIRECTIONS, PIPE
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET
from painted_panels import painted_panels

MODEL = bm.WORLD_SOURCE / 'cmu_map_trinary.yml'
ROOT = 'Structures/Piping/Atmospherics/'
FAMILIES = {'gasFilter':['GasFilter','CMUGasFilter'], 'gasMixer':['GasMixer','CMUGasMixer'],
            'gasMixerF':['CMUGasMixerFlipped']}


def casing(image, half=None):
    # Align the changing half-panels to the same well and outer lip as the idle body.
    if half is None:
        panels = [(l,t,r,b,c,0) for l,t,r,b,c in runs(image)]
    else:
        a = 16*half
        panels = [(a+x,y,a+x+w,y+h,c,n) for x,y,w,h,c,n in
                  painted_panels(image.crop((a,0,a+16,32)))]
    for x,y,right,bottom,c,n in panels:
        # Keep the same raised center in the static and the two moving halves.
        # Split the overlaid paint at the lip so every inset has full backing.
        xs = [x, *(u for u in (8,23) if x < u < right), right]
        ys = [y, *(v for v in (8,24) if y < v < bottom), bottom]
        for l,r in zip(xs,xs[1:]):
            for t,b in zip(ys,ys[1:]):
                rim = l < 8 or t < 8 or r > 23 or b > 24
                top = (.091 if rim else .115) + .00025*n
                yield part(f'Panel {l}.{t}.{n}', [(l-16)/32,(16-b)/32,0 if not n else top-.00025],
                           [(r-16)/32,(16-t)/32,top], '#%02X%02X%02X' % c[:3])


def models():
    src = Sources()
    for d, facing in enumerate(DIRECTIONS):
        cover = None
        for name, owners in FAMILIES.items():
            art = ROOT + name.rstrip('F').lower()+'.rsi'
            idle = src.frame(art,name,d)
            mask = np.asarray(idle)[:,:,3]!=0
            if cover is None:
                cover = mask
            assert np.array_equal(mask,cover)
            body = list(casing(idle))
            on = name+'On'
            halves = [[],[]]
            delays = next(s for s in src.metadata[art]['states'] if s['name']==on)['delays'][d]
            for j in range(len(delays)):
                face = src.frame(art,on,d,j)
                assert np.array_equal(np.asarray(face)[:,:,3]!=0,mask)
                for k,frames in enumerate(halves):
                    frames.append(dict(parts=list(casing(face,k))))
            for k, frames in enumerate(halves):
                prefix = 'CMU3DMapTrinary'+name[3:]+('Detail' if k else '')
                ids = [prefix+v for v in DIRECTIONS]
                poses = {on:dict(frames=frames,delays=delays)}
                if not k:
                    poses = {name:dict(frames=[dict(parts=body)],delays=[1]), **poses}
                yield dict(type='cmu3DModel',id=ids[d],status='draft',
                           label=name+' '+facing+(' powered inlay' if k else ''),
                           referencePrototype=owners[0],sourcePrototypes=owners if not k and not d else [],
                           referenceRsi=art,referenceState=on if k else name,referenceDirection=d,
                           sourceDirections=4,directionalModels=ids,useEntityRotation=True,
                           sourceSpriteRotates=True,sourceSpriteOffset='0,0',yawOffset=RSI_YAW_OFFSET[d],
                           parts=frames[0]['parts'] if k else body,spriteStates=poses,
                           description='See SOURCES_MAP_TRINARY.md.')
        pipe = np.array(src.frame(PIPE,'pipeTrinaryConnectors',d))
        pipe[cover] = 0
        yield dict(type='cmu3DModel',id='CMU3DMapAirScrubberTrinaryDir'+str(d),status='draft',
                   label='Trinary connector '+facing,referencePrototype='GasFilter',sourcePrototypes=[],
                   referenceRsi=PIPE,referenceState='pipeTrinaryConnectors',referenceDirection=d,
                   sourceDirections=4,parts=list(casting(Image.fromarray(pipe),True)),
                   description='See SOURCES_MAP_TRINARY.md.')


def author(check):
    export_batch(MODEL, 'author_map_trinary.py', list(models()), check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
