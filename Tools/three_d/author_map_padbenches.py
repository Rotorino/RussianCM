# CMU14
"""Solaris padded benches, with separate frame tint and unmodified upholstery."""
import argparse
from copy import deepcopy

import numpy as np
from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

MODEL = bm.WORLD_SOURCE / 'cmu_map_padbenches.yml'
ART = 'Structures/Furniture/Bench/comf_bench.rsi'
OWNER = 'BenchComfy'
BASE = 'bench_solo_base'
COVER = 'bench_solo_cover'
IDS = ['CMU3DBenchEndBenchComfy'+s for s in ('South','North','East','West')]


def art(src, i):
    # Clyde linearizes the layer modulation before multiplying its sRGB texture.
    def linear(v):
        return np.where(v <= .04045, v/12.92, ((v+.055)/1.055)**2.4)
    pixels = np.array(src.frame(ART,BASE,i))
    cover = src.frame(ART,COVER,i)
    assert not (pixels[:,:,3].astype(bool) & np.asarray(cover)[:,:,3].astype(bool)).any()
    v = linear(pixels[:,:,:3]/255)*linear(np.array([118,126,130])/255)
    pixels[:,:,:3] = np.rint(255*np.where(v <= .0031308, v*12.92, 1.055*v**(1/2.4)-.055))
    return Image.alpha_composite(Image.fromarray(pixels),cover)


def face(im, north):
    # A separate backrest, risers, deep cushion and bottom stretcher.
    back = (-.25,-.10) if north else (.10,.25)
    for start,end,label,depth in [
            (0,16,'Padded back',back),
            (16,23,'Seat',(-.25,.25)),
            (23,26,'Seat rail',(-.24,.24)),
            (26,29,'End supports',(-.22,.22)),
            (29,32,'Stretcher',(-.22,-.14))]:
        for l,t,r,b,c in runs(im.crop((0,start,32,end)),top=start):
            if c[3] == 64:
                # Two non-solid shadow rows under the seat, between the feet.
                assert (l,t,r,b) == (4,27,28,29)
                yield part('Floor shadow',[-.375,-1/32,.001],[.375,1/32,.003],
                           '#00000040',singleSided=True)
                continue
            assert c[3] == 255
            near,far = depth
            if b > 29 and (r <= 4 or l >= 28):
                far = .22
            yield part(label,[(l-16)/32,near,(32-b)/24],[(r-16)/32,far,(32-t)/24],
                       '#%02X%02X%02X'%c[:3])
    for x in (-.45,.45):
        yield part('Rear foot',[x-.035,.13,0],[x+.035,.21,.125],'#160F19')


def end(im, west):
    # The side prints are plan views. The full-width back and inset pad
    # share the same floor and seat elevations as the two long elevations.
    edge = 19 if west else 13
    for l,r in ((0,edge),(edge,32)):
        back = (l == 0) != west
        for x,t,right,b,c in runs(im.crop((l,0,r,32)),left=l):
            assert c[3] == 255
            yield part('Back' if back else 'Seat',[(x-16)/32,(16-b)/32,.25],
                       [(right-16)/32,(16-t)/32,1 if back else 2/3], '#%02X%02X%02X'%c[:3])
    for y in (-.315,.13):
        yield part('End support',[-.20,y-.04,0],[.20,y+.04,.25],'#160F19')
    yield part('Stretcher',[-.04,-.275,.03],[.04,.09,.11],'#231824')


def models():
    src = Sources()
    for i,uid in enumerate(IDS):
        im = art(src,i)
        parts = list(face(im,i==1) if i < 2 else end(im,i==3))
        yield dict(type='cmu3DModel', id=uid, status='draft', label='Padded bench '+uid.removeprefix('CMU3DBenchEndBenchComfy'),
                   sourcePrototypes=[OWNER] if i==0 else [], referencePrototype=OWNER,
                   referenceRsi=ART, referenceState=BASE, sourceDirections=4, referenceDirection=i,
                   directionalModels=IDS, sourceSpriteOffset='0,0',useEntityRotation=True,
                   yawOffset=RSI_YAW_OFFSET[i], parts=deepcopy(parts),
                   spriteStates={BASE:dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Padded solo bench. See SOURCES_MAP_PADBENCHES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    export_batch(MODEL, 'author_map_padbenches.py', models(), parser.parse_args().check)
