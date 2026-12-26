"""Build the television cabinet and animated phosphor screen from four RSI views."""
import argparse
from itertools import groupby

import numpy as np

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, FIXTURE_OUTPUT, RSI_YAW_OFFSET
from map_fixture_surfaces import FixtureSurfaces
from planet_placed_glb_check import placed_meshes

RSI = '_RMC14/Structures/Machines/computer.rsi'
STATE = 'security_det'
MODEL = bm.WORLD_SOURCE / 'cmu_map_crt_televisions.yml'
IDS = ['CMU3DBlueSignalCRTTV'] + ['CMU3DBlueSignalCRTTV'+s for s in ('North','East','West')]
# Front, back, image on the observer's left, image on the observer's right.
FACES = [(0,1,2,3), (1,0,3,2), (2,3,1,0), (3,2,0,1)]


def row_span(image, y):
    span = image.crop((0,y,32,y+1)).getchannel('A').getbbox()
    if span:
        left,_,right,_ = span
        assert image.crop((left,y,right,y+1)).getchannel('A').getextrema() == (255,255)
        return left,right
    return None


def cabinet(pool, images, direction, frame):
    front,back,left,right = [images[i] for i in FACES[direction]]
    top, bottom = front.getbbox()[1::2]
    bands = []
    for y in range(top,bottom):
        spans = tuple(row_span(image,y) for image in (front,back,left,right))
        assert spans[0] and spans[1]
        bands.append(spans)
    parts = []
    for spans, group in groupby(enumerate(bands,top), key=lambda entry:entry[1]):
        rows = [y for y,_ in group]
        start,end = rows[0],rows[-1]+1
        # The front and rear artworks have one extra row at the crown.
        # Keep that lip as a narrow return across the top.
        l,r = spans[0]
        near,far = spans[3] or row_span(right,start+1)
        x0,x1 = (l-16)/32,(r-16)/32
        y0,y1 = (near-16)/32,(far-16)/32
        z0,z1 = (bottom-end)/32,(bottom-start)/32
        base = '#%02X%02X%02X' % front.getpixel((l,start))[:3]
        parts.append(part('Cabinet shell', [x0,y0,z0], [x1,y1,z1], base))
        eps = .00025
        surfaces = [
            (front,spans[0],'Front',[x0,y0-eps,z0],[x1,y0,z1],'XZ',False),
            (back,spans[1],'Rear',[x0,y1,z0],[x1,y1+eps,z1],'XZ',True),
            (left,spans[2],'Left',[x0-eps,y0,z0],[x0,y1,z1],'YZ',False),
            (right,spans[3],'Right',[x1,y0,z0],[x1+eps,y1,z1],'YZ',True),
        ]
        for image,span,face,lo,hi,axis,flip in surfaces:
            if span is None:
                continue
            ink = pool.crop(f'D{direction}F{frame}Y{start}{face}', image, (span[0],start,span[1],end))
            parts.append(part(face+' print',lo,hi,'#FFFFFF',surface=ink,surfaceAxis=axis,surfaceFlipU=flip))
    return parts


def models(pool, source):
    frames = [[source.frame(RSI,STATE,d,f) for d in range(4)] for f in range(8)]
    state = next(s for s in source.metadata[RSI]['states'] if s['name']==STATE)
    for direction,uid in enumerate(IDS):
        poses = [dict(parts=cabinet(pool,images,direction,f)) for f,images in enumerate(frames)]
        yield dict(type='cmu3DModel',id=uid,label='Blue-signal CRT television',status='draft',
                   sourcePrototypes=['RMCTelevision'] if direction==0 else [],referencePrototype='RMCTelevision',
                   referenceRsi=RSI,referenceState=STATE,sourceDirections=4,referenceDirection=direction,
                   directionalModels=IDS,yawOffset=RSI_YAW_OFFSET[direction],sourceSpriteRotates=True,
                   useEntityRotation=True,sourceSpriteOffset='0,0',placement='surface',parts=poses[0]['parts'],
                   spriteStates={STATE:dict(frames=poses,delays=state['delays'][direction])},
                   description='Directional CRT case and animated blue screen. See SOURCES_MAP_CRT_TELEVISIONS.md.')


def check_pixels(entries, source):
    y,x = np.indices((32,32))
    probes = np.column_stack(((x.ravel()-15.5)/32,(25.5-y.ravel())/32))
    samples = 0
    for direction,entry in enumerate(entries):
        elapsed = 0
        for frame,delay in enumerate(entry['spriteStates'][STATE]['delays']):
            roots,trace = placed_meshes(FIXTURE_OUTPUT/(entry['id']+'.glb'),standalone=True,
                                        animation=STATE,seconds=elapsed+delay/2)
            actual = trace(roots[None],probes,front=True,highest=True)[1].reshape(32,32,4)
            stock = np.asarray(source.frame(RSI,STATE,direction,frame))
            ink = stock[:,:,3]>0
            assert np.array_equal(actual[:,:,3],stock[:,:,3]) and np.array_equal(actual[ink],stock[ink]), (direction,frame)
            samples += int(ink.sum())
            elapsed += delay
    print(f'All 32 CRT frames matched across {samples} painted samples.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    source = Sources()
    pool = FixtureSurfaces('CrtTelevision',52566,53247,check,reuse_crops=True)
    entries = list(models(pool,source))
    pool.finish()
    export_batch(MODEL,'author_map_crt_televisions.py',entries,check)
    check_pixels(entries,source)
