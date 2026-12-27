# CMU14 - saved fixture artwork and contact validation.
"""Alien colony bed with a woven cushion, metal trim and a split apron."""
import argparse
import numpy as np
from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_alienbed.yml'
ART = '_RMC14/Structures/Furniture/bed.rsi'
STATE = 'alien_bed'


def geometry(image):
    pixels = np.array(image)
    for x in (-.438,.315):
        for y in (-.395,-.085):
            yield part('Inset leg', [x,y,0], [x+.085,y+.074,.331], '#21201E')
    def patch(label, rect, base, top, color):
        l,t,r,b = rect
        return part(f'{label} {l}.{t}', [(l-16)/32,(16-b)/32,base],
                    [(r-16)/32,(16-t)/32,top], '#%02X%02X%02X' % tuple(color[:3]))
    # The diagonal threads are discontinuous. Span the whole cushion with
    # fabric first, then add the contrasting threads above its surface.
    for t,b in ((14,16),(16,18),(19,20),(20,23)):
        region = pixels[t:b,2:30]
        colors,counts = np.unique(region.reshape(-1,4),axis=0,return_counts=True)
        body = colors[counts.argmax()]
        assert np.all(region[:,:,3]==255)
        yield patch('Woven panel',(2,t,30,b),.331,.472,body)
        region[(region==body).all(axis=2)] = 0
    # The repeated metal rails run behind two vertical ribs. Keep each
    # uninterrupted rail as one part, with the cast ribs proud of its face.
    for row in (27,28,29,30):
        ink = pixels[row,6].copy()
        yield patch('Crossbar',(4,row,31,row+1),.331,.396,ink)
        line = pixels[row,4:31]
        line[(line==ink).all(axis=1)] = 0
    for x in (4,13,22,30):
        yield patch('Upright',(x,28,x+1,31),.396,.399,pixels[28,x])
        pixels[28,x] = pixels[30,x] = 0
    for l,t,r,b,c in runs(Image.fromarray(pixels)):
        if t>=26:
            yield patch('Lower apron',(l,t,r,b),.399 if t==29 and l in (4,13,22,30) else .396 if t>=27 and b<=31 and l>=4 and r<=31 else .331,.402,c)
        elif l>=2 and r<=30 and any(t>=start and b<=end for start,end in ((14,18),(19,23))):
            yield patch('Weft',(l,t,r,b),.472,.475,c)
        else:
            yield patch('Edge and binding',(l,t,r,b),.331,.478,c)


def author(check):
    entry = dict(type='cmu3DModel', id='CMU3DMapAlienBed', status='draft',
                 label='Alien bed', sourcePrototypes=['RMCBedAlien'], referencePrototype='RMCBedAlien',
                 referenceRsi=ART, referenceState=STATE, sourceDirections=1, useEntityRotation=False,
                 description='See SOURCES_MAP_ALIENBED.md for original upholstery and inferred frame.',
                 parts=list(geometry(Sources().frame(ART, STATE))))
    export_batch(MODEL,'author_map_alienbed.py',[entry],check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
