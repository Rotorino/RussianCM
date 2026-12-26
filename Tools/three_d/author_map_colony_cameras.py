"""Colony surveillance housings, mounting feet and live indicator frames."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources
from map_fixture_batch import RSI_YAW_OFFSET, export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_colony_cameras.yml'
RSI = 'Structures/Wallmounts/camera.rsi'
REFS = ['CMUSurveillanceCameraColony'+network for network in ('WEYU','CMB','GOVFOR')]
REFS += ['SurveillanceCamera'+network for network in
         ('Security','General','Medical','Supply','Engineering','Service','Command','Science')]
DIRECTIONS = ('South','North','East','West')
STATES = ('camera','camera_off','camera_in_use')


def camera_frame(image, direction):
    pixels = np.asarray(image)
    y,x = np.indices(pixels.shape[:2])
    # Station-frame normal points from the wall into the room. Distance from
    # the five-pixel terminal mounting foot determines physical relief.
    toward = (y,-y,x,-x)[direction]
    visible = pixels[:,:,3] > 0
    height = toward[pixels[:,:,3]==255].max()-toward
    side = (x,x,-y,-y)[direction]
    opaque = pixels[:,:,3]==255
    groups = [('Mount plate',(height==0)&opaque,0,.045), ('Swivel arm',(height>0)&(height<4)&opaque,.022,.124),
              ('Camera shell',(height>=4)&opaque,.095,.254),('Indicator glow',visible & ~opaque,.266,.267)]
    result = []
    rebuilt = np.zeros_like(pixels)
    for label,mask,back,front in groups:
        selected = mask
        for color in np.unique(pixels[selected],axis=0):
            region = selected & (pixels==color).all(axis=2)
            for (x0,y0,x1,y1),_ in rectangles(region):
                rebuilt[y0:y1,x0:x1] = color
                sub = np.s_[y0:y1,x0:x1]
                z0,z1 = 1.95+height[sub].min()/32,1.95+(height[sub].max()+1)/32
                a,b = ((side[sub].min()-16)/32,(side[sub].max()+1-16)/32) if direction<2 else (
                    (side[sub].min()+15)/32,(side[sub].max()+16)/32)
                rear,face = -.522+back,-.522+front
                # Give the glass/indicator a proud face on the casing.
                if label=='Camera shell' and (color[1]>color[0]*1.25 or color[0]>color[1]*1.25):
                    face += .012
                start,end = (([a,-face,z0],[b,-rear,z1]),([a,rear,z0],[b,face,z1]),
                             ([rear,a,z0],[face,b,z1]),([-face,a,z0],[-rear,b,z1]))[direction]
                ink = '#%02X%02X%02X'%tuple(color[:3]) if color[3]==255 else '#%02X%02X%02X%02X'%tuple(color)
                result.append(dict(label=label,min=start,max=end,color=ink))
    assert np.array_equal(rebuilt,pixels)
    l,t,r,b = Image.fromarray(opaque).getbbox()
    projected = Image.new('RGBA', image.size)
    for p in result:
        lo,hi = np.array(p['min']),np.array(p['max'])
        z0,z1 = np.rint((np.array([lo[2],hi[2]])-1.95)*32).astype(int)
        if direction < 2:
            x0,x1 = np.rint(np.array([lo[0],hi[0]])*32+16).astype(int)
            y0,y1 = (b-z1,b-z0) if direction==0 else (t+z0,t+z1)
        else:
            y0,y1 = np.rint(16-np.array([hi[1],lo[1]])*32).astype(int)
            x0,x1 = (r-z1,r-z0) if direction==2 else (l+z0,l+z1)
        projected.paste(p['color'],(x0,y0,x1,y1))
    assert projected.tobytes()==image.tobytes()
    return dict(parts=result)


def camera_models(assembly):
    source=Sources()
    family='ColonyCameraAssembly' if assembly else 'ColonyCamera'
    refs=['SurveillanceCameraAssembly'] if assembly else REFS
    states=('camera_off',) if assembly else STATES
    ids=['CMU3DMap'+family+d for d in DIRECTIONS]
    for direction,uid in enumerate(ids):
        poses={}
        for state in states:
            source.frame(RSI,state,direction)
            meta=next(s for s in source.metadata[RSI]['states'] if s['name']==state)
            delays=meta.get('delays',[[1]]*4)[direction]
            poses[state]=dict(frames=[camera_frame(source.frame(RSI,state,direction,i),direction)
                                      for i in range(len(delays))],delays=delays)
        label='Surveillance camera assembly' if assembly else 'Colony surveillance camera'
        yield dict(type='cmu3DModel',id=uid,label=label+' '+DIRECTIONS[direction],status='draft',
                   sourcePrototypes=refs if direction==0 else [],referencePrototype=refs[0],referenceRsi=RSI,
                   referenceState=states[0],sourceDirections=4,referenceDirection=direction,directionalModels=ids,
                   sourceSpriteRotates=True,sourceSpriteOffset='0,0' if assembly else '0,-0.5',useEntityRotation=True,
                   yawOffset=RSI_YAW_OFFSET[direction],parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
                   description='Wall camera, articulated bracket and status glass. See SOURCES_MAP_COLONY_CAMERAS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    models=[*camera_models(False),*camera_models(True)]
    export_batch(MODEL,'author_map_colony_cameras.py',models,parser.parse_args().check)
