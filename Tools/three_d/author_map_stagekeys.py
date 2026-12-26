# CMU14
"""Freestanding keyboards in the four source directions."""
import argparse
from copy import deepcopy

from PIL import Image

import build_models as bm
from author_map_stockhides import relief
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch, RSI_YAW_OFFSET

MODEL = bm.WORLD_SOURCE / 'cmu_map_stagekeys.yml'
ART = 'Objects/Fun/Instruments/structureinstruments.rsi'
FACES = ('South', 'North', 'East', 'West')
KEYS = [('UprightPianoInstrument','piano-upright',1.26),
        ('ChurchOrganInstrument','church-organ',1.56),
        ('MinimoogInstrument','minimoog',.94)]


def panels(frame, state, face, height):
    # Keep the cabinet on the floor even for views with transparent lower rows.
    _, top, _, base = frame.getbbox()
    pitch = height / (base-top)
    if face >= 2:
        # The end views include the foreshortened keyboard in the silhouette.
        zones = [(0,32,.408,.408,'Synthesizer end')] if state == 'minimoog' else [
            (0,12,.385,.385,'Upper casing'),(12,24,.41,.41,'Keyboard cheek'),
            (24,32,.375,.375,'Lower casing')]
    elif state == 'minimoog':
        zones = [(0,13,.18,.29,'Controls'),(13,27,.31,.29,'Keyboard'),(27,32,.23,.22,'Plinth')]
    elif state == 'church-organ':
        zones = [(0,20,.19,.32,'Pipe case'),(20,26,.36,.32,'Manual'),(26,32,.26,.29,'Pedal case')]
    else:
        zones = [(0,20,.14,.24,'Soundboard'),(20,26,.31,.24,'Keyboard'),(26,32,.26,.20,'Pedals and legs')]
    for t,b,front,rear,label in zones:
        if face == 0 and state != 'minimoog':
            front,rear = rear,front
        mask = Image.new('RGBA',frame.size)
        mask.paste(frame.crop((0,t,32,b)),(0,t))
        for box in relief(mask,.001,0):
            l,y1,_ = box['min']
            r,y2,d = box['max']
            yield part(label,[l,-front-d,(base-16+32*y1)*pitch],
                       [r,rear,(base-16+32*y2)*pitch],box['color'])


def models():
    src = Sources()
    for owner,state,height in KEYS:
        ids = ['CMU3DMapStage'+owner+face for face in FACES]
        for i,uid in enumerate(ids):
            pieces = list(panels(src.frame(ART,state,i),state,i,height))
            yield dict(type='cmu3DModel',id=uid,label=owner+' '+FACES[i],status='draft',
                       sourcePrototypes=[owner] if not i else [],referencePrototype=owner,
                       referenceRsi=ART,referenceState=state,sourceDirections=4,referenceDirection=i,
                       sourceSpriteOffset='0,0',directionalModels=ids,yawOffset=RSI_YAW_OFFSET[i],
                       sourceSpriteRotates=True,useEntityRotation=True,placement='floor',parts=pieces,
                       spriteStates={state:dict(frames=[dict(parts=deepcopy(pieces))],delays=[1])},
                       description='See SOURCES_MAP_STAGEKEYS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_stagekeys.py',models(),parser.parse_args().check)
