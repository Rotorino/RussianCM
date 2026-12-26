"""Signal pushbuttons with independent caution surrounds and translucent indicator layers."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces


MODEL = bm.WORLD_SOURCE / 'cmu_map_pushbuttons.yml'
SWITCH = 'Structures/Wallmounts/switch.rsi'
FRAME = 'Structures/Wallmounts/switch-frame.rsi'
PREFIX = 'CMU3DMapSignalControl'
FACES = ('South','North','East','West')
BACKINGS = ['WallShuttle','CMWallSolaris','CMWallRock','WallSolid','CMWallMetalAlmayer','CMWallReinforcedAlmayer',
            'ReinforcedPlasmaWindow','ShuttleWindow','RMCGrille','WallPlastitaniumIndestructible']
OWNERS = {
    'base': ['SignalButton','SignalButtonDirectional'],
    'caution': ['ButtonFrameCaution'],
    'caution-security': ['ButtonFrameCautionSecurity'],
}


def mounting_frame(image, direction):
    # Undo the source turn for a local wall face. The directional rows shift
    # the button and surround together along the apparent depth of the wall.
    return image.rotate((0,180,-90,90)[direction])


def housing(pool, source, state, direction, prefix):
    layers = [('Frame',state,.03)] if state!='base' else [
        ('Housing','base',.055), ('Cap','button',.079), ('Light','button-unshaded',.081)]
    rsi = SWITCH if state=='base' else FRAME
    center = 1.30 + (0,6,4,4)[direction]/32
    parts = []
    for label,pose,depth in layers:
        image = mounting_frame(source.frame(rsi,pose,direction),direction)
        for index,rect in enumerate(alpha_rectangles(image)):
            l,t,r,b = rect
            low = [(l-16)/32,-.501-depth,center+(16-b)/32]
            high = [(r-16)/32,-.501,center+(16-t)/32]
            if label!='Light':
                rgba = np.asarray(image.crop(rect))
                color = '#%02X%02X%02X'%tuple(np.median(rgba[:,:,:3],axis=(0,1)).astype(int))
                if label=='Cap':
                    high[1] -= .056
                parts.append(part(label,low,high,color))
            surface = pool.crop(prefix+label+str(index),image,rect)
            face = part(label+' face',[low[0],low[1]-.001,low[2]],[high[0],low[1],high[2]],
                        '#FFFFFF',surface=surface,surfaceAxis='XZ')
            if label=='Light':
                face['unshaded'] = True
            parts.append(face)
    return parts


def models(pool):
    source = Sources()
    for state,owners in OWNERS.items():
        rsi = SWITCH if state=='base' else FRAME
        ids = [PREFIX+state.title().replace('-','')+face for face in FACES]
        for i,uid in enumerate(ids):
            parts = housing(pool,source,state,i,uid[len(PREFIX):])
            yield dict(type='cmu3DModel',id=uid,label=owners[0]+' '+FACES[i],status='draft',
                       sourcePrototypes=owners if i==0 else [],referencePrototype=owners[0],referenceRsi=rsi,
                       referenceState=state,sourceDirections=4,referenceDirection=i,directionalModels=ids,
                       sourceSpriteOffset='0,-0.25',sourceSpriteRotates=True,useEntityRotation=True,
                       wallMounted=True,fitInsideWall=True,backWallMountTargets=BACKINGS,
                       parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                       description='See SOURCES_MAP_PUSHBUTTONS.md for the control and surround artwork.')


def author(check):
    pool = FixtureSurfaces('PushButtons',36864,53247,check,reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_pushbuttons.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
