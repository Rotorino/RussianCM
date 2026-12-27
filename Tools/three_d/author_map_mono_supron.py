"""Static colony Mono Supron props with separate flipped and damaged prints."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_mono_supron.yml'
RSI = '_RMC14/Structures/Vehicles/vehicles.rsi'
OWNER = 'RMCPropVehicleMonoSupron'
PREFIX = 'CMU3DMapVehicleMonoSupron'
VEHICLES = {
    'BlackDestroyed': 'mizutani_black_damage',
    'BlackDestroyedFlipped': 'mizutani_black_damage_f',
    'BlackFlipped': 'mizutani_black_f',
    'BlueDestroyed': 'mizutani_blue_damage',
    'BlueOffset': 'mizutani_blue_f',
    'BrownDestroyed': 'mizutani_brown_damage',
    'BrownDestroyedFlipped': 'mizutani_brown_damage_f',
    'DesatBlue': 'mizutani_desatblue',
    'DesatBlueDestroyedFlipped': 'mizutani_desatblue_damage_f',
    'GreenDestroyed': 'mizutani_green_damage',
    'GreenFlipped': 'mizutani_green_f',
    'LightBlueDestroyed': 'mizutani_lightblue_damage',
    'OrangeFlipped': 'mizutani_orange_f',
    'PinkFlipped': 'mizutani_pink_f',
    'Purple': 'mizutani_purple',
    'PurpleDestroyedFlipped': 'mizutani_purple_damage_f',
    'Red': 'mizutani_red',
    'RedDestroyed': 'mizutani_red_damage',
    'RedDestroyedFlipped': 'mizutani_red_damage_f',
    'RedOffset': 'mizutani_red',
    'Shell': 'mizutani_shell',
    'ShellFlipped': 'mizutani_shell_f',
    'TaxiDestroyedFlipped': 'mizutani_taxi_damage_f',
    'TaxiFlipped': 'mizutani_taxi_f',
    'Turquoise': 'mizutani_turquoise',
    'TurquoiseDestroyedFlipped': 'mizutani_turquoise_damage_f',
    'TurquoiseFlipped': 'mizutani_turquoise_f',
    'TurquoiseOffset': 'mizutani_turquoise_f',
    'WY': 'mizutani_wy',
    'WYDestroyed': 'mizutani_wy_damage',
    'WYDestroyedFlipped': 'mizutani_wy_damage_f',
    'WYFlipped': 'mizutani_wy_f',
}


def sections(state):
    y,x = np.indices((64,64))
    if state.endswith('_f'):
        x = 62-x
    shell = 'shell' in state
    wreck = shell or 'damage' in state
    if not shell:
        yield 'Tires', (y>=49)&(((x>=13)&(x<26))|((x>=42)&(x<55))), .452, .445
    yield 'Sill', y>=51, .339, 0
    yield 'Bumper', (y>=44)&((x<7)|(x>=57)), .461, 0
    yield 'Chassis', y>=47, .404, 0
    yield 'Nose', x<11, .397, 0
    yield 'Roof', y<29, .326, 0
    yield 'Rear glass', (x>=53)&(y<37), .301, 0
    yield 'Windscreen', (x<22)&(y<36), .332, 0
    yield 'Cabin', (y<42)&(x<49), .276 if wreck else .381, .253 if wreck else .345
    yield 'Body', y>=0, .388 if wreck else .438, 0


def assembly(pool, image, state):
    pixels = np.asarray(image)
    remaining = pixels[:,:,3] == 255
    assert image.size==(64,64) and set(np.unique(pixels[:,:,3])) <= {0,242,255}
    bottom = image.getbbox()[3]
    parts = []

    def block(label, rect, near, far, color, **extra):
        left,top,right,base = rect
        parts.append(part(label,[(left-32)/32,near,(bottom-base)/32],
                          [(right-32)/32,far,(bottom-top)/32],color,**extra))

    # Four damaged trim pixels have partial coverage. Keep their actual alpha
    # on the surface and leave the body open behind them.
    translucent = pixels[:,:,3] == 242
    if translucent.any():
        trim = np.zeros_like(pixels)
        trim[translucent] = pixels[translucent]
        trim[translucent,3] = 255
        face = Image.fromarray(trim)
        for i,rect in enumerate(alpha_rectangles(face)):
            ink = pool.crop(state.replace('_','')+'Trim'+str(i),face,rect)
            block('Damaged trim',rect,-.388,.388,'#FFFFFFF2',surface=ink,surfaceAxis='XZ',singleSided=True)

    for label,mask,depth,gap in sections(state):
        used = remaining & mask
        if not used.any():
            continue
        remaining &= ~used
        region = np.zeros_like(pixels)
        region[used] = pixels[used]
        face = Image.fromarray(region)
        color = '#%02X%02X%02X' % tuple(np.median(pixels[used,:3],axis=0).astype(int))
        for rect in alpha_rectangles(face):
            if gap:
                block(label+' near',rect,-depth,-gap,color)
                block(label+' far',rect,gap,depth,color)
            else:
                block(label,rect,-depth,depth,color)
        rect = face.getbbox()
        ink = pool.crop(state.replace('_','')+label.replace(' ',''),face,rect)
        block(label+' paint',rect,-depth-.001,-depth,'#FFFFFF',surface=ink,surfaceAxis='XZ')
        block(label+' reverse',rect,depth,depth+.001,'#FFFFFF',surface=ink,surfaceAxis='XZ')
    if 'shell' not in state:
        # Read both axle centers from the two contact runs, including the
        # one-pixel shift of the damaged sheet. Keep the painted outer tread.
        contact = np.flatnonzero(pixels[bottom-1,:,3])
        runs = np.split(contact,np.flatnonzero(np.diff(contact)>1)+1)
        assert len(runs)==2, (state,contact)
        for run in runs:
            cx = ((run[0]+run[-1]+1)*.5-32)/32
            for side in (-1,1):
                for label,radius,inner,outer,color in [
                        ('Tire',.143,.258,.446,'#191C20'),('Inner rim',.098,.244,.259,'#505456'),
                        ('Hub',.054,.226,.245,'#292D31')]:
                    a,b = sorted((side*inner,side*outer))
                    parts.append(part(label,[float(cx-radius),a,.143-radius],
                                      [float(cx+radius),b,.143+radius],color,shape='CylinderY'))
            parts.append(part('Axle',[float(cx-.025),-.228,.118],[float(cx+.025),.228,.168],
                              '#2D3033',shape='CylinderY'))
    # Close the recessed side glazing at the ends, floor and roof. The cabin
    # remains hollow between the two source prints.
    for x in (22,48):
        x = 62-x if state.endswith('_f') else x
        block('Pillar',(x,29,x+1,42),-.252,.252,'#262A2D')
    block('Cabin floor',(18,41,44,42),-.254,.254,'#252729')
    assert not remaining.any() and len(parts)<=128,(state,len(parts))
    return parts


def author(check):
    pool = FixtureSurfaces('MonoSupron',49798,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for suffix,state in VEHICLES.items():
        owner = OWNER+suffix
        parts = assembly(pool,src.frame(RSI,state),state)
        y = .8 if suffix.endswith('Offset') else .5
        # The standard two-tile sprite is offset by half a tile in each axis.
        # The physics fixture spans y=-.5 to +.5. Retain the extra .3 on offset prototypes.
        entries.append(dict(type='cmu3DModel',id=PREFIX+suffix,label='Mono Supron '+suffix,status='draft',
            sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=RSI,referenceState=state,
            sourceDirections=1,sourceSpriteOffset=[.5,y],useEntityRotation=True,sourceSpriteRotates=True,
            groundOffset=[.5,round(y-.5,2)],rotateGroundOffset=True,parts=parts,
            spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
            description='See SOURCES_MAP_MONO_SUPRON.md for the original vehicle art and pivot.'))
    pool.finish()
    export_batch(MODEL,'author_map_mono_supron.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
