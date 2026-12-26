# CMU14 - saved fixture artwork and contact validation.
"""Stock ChemMaster 4000 with a fixed enclosure and separate powered display."""
import argparse
from copy import deepcopy

import build_models as bm
from author_map_ceramics import panels
from author_map_powerpacks import WHITE
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_mixercases.yml'
OWNER = 'ChemMaster'
ART = 'Structures/Machines/mixer.rsi'
ID = 'CMU3DMapMixerCase'
CASE, SCREEN = 'mixer_empty', 'mixer_screens'


def section(image, label, bounds, front, rear, lit=False):
    left, top, right, bottom = bounds
    # Each physical section fits the first 14-row band of the ceramic partitioner.
    assert bottom-top <= 14
    local = image.crop(bounds).crop((0,0,32,32))
    for x,y,u,v,color,inlay in panels(local):
        x,u,y,v = x+left,u+left,y+top,v+top
        # At the three diagonal elbows the stock pixels meet at a single
        # corner. Extend only the inside edge to give each arm a bearing face.
        if label == 'Beaker holder' and x == 2:
            u += .25
        a,b = (front-.004,front) if inlay else (front,rear)
        assert color[3] == 255
        material = dict(surface=WHITE, surfaceAxis='XZ', unshaded=True) if lit else {}
        yield part(f'{label} {x}.{y}'+(' inlay' if inlay else ''),
                   [(x-16)/32,a,(32-v)/32],[(u-16)/32,b,(32-y)/32],
                   '#%02X%02X%02X'%color[:3], **material)


def cabinet(image):
    yield from section(image,'Upper housing',(7,0,25,6),-.246,.275)
    yield from section(image,'Beaker holder',(2,6,7,14),-.13,.014)
    for bounds in ((7,6,10,17),(22,6,25,17),(10,6,22,7),(10,16,22,17)):
        yield from section(image,'Display bezel',bounds,-.283,.275)
    yield from section(image,'Keypad',(7,17,25,24),-.312,.275)
    yield from section(image,'Plinth',(6,24,26,32),-.35,.32)
    # The two upper corners of the glass remain visible under every frame.
    color = image.getpixel((10,7))
    assert color == image.getpixel((21,7))
    yield part('Recessed display support',[-6/32,-.25,16/32],[6/32,.275,25/32],
               '#%02X%02X%02X'%color[:3])


def author(check):
    src = Sources()
    image = src.frame(ART, CASE)
    body = list(cabinet(image))
    states = {}
    for state in (CASE, SCREEN):
        meta = next(row for row in src.metadata[ART]['states'] if row['name']==state)
        delays, = meta['delays']
        frames = []
        for i in range(len(delays)):
            glass = src.frame(ART,state,frame=i)
            if state == SCREEN:
                assert glass.getbbox() == (10,7,22,16)
                assert {p for p in ((u,v) for u in range(10,22) for v in range(7,16))
                        if not glass.getpixel(p)[3]} == {(10,7),(21,7)}
            parts = deepcopy(body)
            parts.extend(section(glass,'Display glass',(10,7,22,16),-.261,-.25,state==SCREEN))
            frames.append(dict(parts=parts))
        states[state] = dict(frames=frames,delays=delays)
    entry = dict(type='cmu3DModel',id=ID,status='draft',placement='surface',label='ChemMaster 4000',
                 sourcePrototypes=[OWNER],referencePrototype=OWNER,referenceRsi=ART,
                 referenceState=CASE,sourceDirections=1,referenceDirection=0,
                 sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                 parts=deepcopy(states[CASE]['frames'][0]['parts']),spriteStates=states,
                 description='Empty beaker holder and powered display. See SOURCES_MAP_MIXERCASES.md.')
    export_batch(MODEL,'author_map_mixercases.py',[entry],check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
