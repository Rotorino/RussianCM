"""Area power controller housings, maintenance faces and animated status strips."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE/'cmu_map_area_power.yml'
RSI = '_RMC14/Structures/Power/apc.rsi'
REFS = ['CMApc','CMApcNoPower','CMApcAlmayer']
DIRS = ('South','North','East','West')
TURN = (None,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_270,Image.Transpose.ROTATE_90)
DISPLAYS = ('display-charging','display-full','display-lack')
SERVICE = ('apcewires','apc1','apc2')
LAMPS = ('apcox-0','apcox-1','apco0-2','apco1-2','apco2-2')


def frame(pool,lights,source,direction,state,index):
    working = state in DISPLAYS
    image = source.frame(RSI,'base' if working else state,direction)
    overlay = Image.new('RGBA', image.size)
    if working:
        overlay = source.frame(RSI,state,direction,index)
        for lamp in LAMPS:
            overlay = Image.alpha_composite(overlay,source.frame(RSI,lamp,direction))
        image = Image.alpha_composite(image,overlay)
    if TURN[direction] is not None:
        image = image.transpose(TURN[direction])
        overlay = overlay.transpose(TURN[direction])
    luminous = np.asarray(overlay)[:,:,3] != 0
    base = source.frame(RSI,'base',direction)
    if TURN[direction] is not None:
        base = base.transpose(TURN[direction])
    left,top,right,bottom = base.getbbox()
    pixels = np.asarray(image)
    y,x = np.indices(pixels.shape[:2])
    # Keep the printed edges at the source X positions. Normalize the direction's
    # foreshortening in height against the closed case, including for exposed wires.
    zscale = .49/(bottom-top)
    # Center the physical case at the actual footprint in the padded RSI.
    # The separate SpriteSetRenderOrder offset is still applied at placement.
    depth_shift = (48-(top+bottom)/2)/32 + (.644+.502)/2
    def bounds(rect,near,far):
        l,t,r,b = rect
        return [(l-48)/32,near+depth_shift,1.12+(bottom-b)*zscale],[(r-48)/32,far+depth_shift,1.12+(bottom-t)*zscale]
    outer = (x<=left+1)|(x>=right-2)|(y<=top)|(y>=bottom-1)
    colors = pixels[:,:,:3].astype(int)
    indicators = colors.max(axis=2)-colors.min(axis=2)>40
    remaining = pixels[:,:,3]>0
    parts = []
    for label,mask,front in (
            ('Case rim',outer,-.644),('Status lamps' if working else 'Exposed fittings',indicators,-.635),
            ('Display inset' if working else 'Service well',np.ones_like(remaining),-.617 if working else -.556)):
        mask = mask & remaining
        if not mask.any():
            continue
        remaining &= ~mask
        layer = np.zeros_like(pixels)
        layer[mask] = pixels[mask]
        ink = Image.fromarray(layer)
        tint = '#%02X%02X%02X' % tuple(np.median(colors[mask],axis=0).astype(int))
        for rect in alpha_rectangles(ink):
            parts.append(part(label,*bounds(rect,front,-.502),tint))
        rect = ink.getbbox()
        surface = pool.crop(DIRS[direction]+state.replace('-','')+str(index)+label.replace(' ',''),
                            ink,rect)
        parts.append(part(label+' face',*bounds(rect,front-.001,front),'#FFFFFF',surface=surface,surfaceAxis='XZ'))
        light = mask & luminous
        if light.any():
            if np.array_equal(mask,light):
                parts[-1]['unshaded'] = True
            else:
                printed = np.zeros_like(pixels)
                printed[light] = pixels[light]
                art = Image.fromarray(printed)
                rect = art.getbbox()
                surface = lights.crop(DIRS[direction]+state.replace('-','')+str(index)+label.replace(' ',''),
                                      art,rect)
                parts.append(part('Unshaded '+label,*bounds(rect,front-.002,front-.001),'#FFFFFF',
                                  surface=surface,surfaceAxis='XZ',unshaded=True))
    reconstruction = Image.new('RGBA',image.size)
    illumination = Image.new('L',image.size)
    for p in sorted(parts,key=lambda p:p['min'][1],reverse=True):
        lo,hi = p['min'],p['max']
        rect = (round(48+32*lo[0]),round(bottom-(hi[2]-1.12)/zscale),
                round(48+32*hi[0]),round(bottom-(lo[2]-1.12)/zscale))
        if 'surface' in p:
            textures = lights.textures if p['surface'] in lights.entries else pool.textures
            with Image.open(textures/(p['surface']+'.png')) as tile:
                reconstruction.alpha_composite(tile,rect[:2])
                illumination.paste(255 if p.get('unshaded') else 0,rect,tile.getchannel('A'))
        else:
            reconstruction.paste(p['color'],rect)
            illumination.paste(0,rect)
    assert np.array_equal(np.asarray(illumination)>0,luminous)
    actual = np.asarray(reconstruction)
    assert np.array_equal(actual[:,:,3],pixels[:,:,3]) and np.array_equal(actual[pixels[:,:,3]>0],pixels[pixels[:,:,3]>0])
    return dict(parts=parts)


def models(pool,lights):
    source = Sources()
    source.frame(RSI,'base')
    states = {s['name']:s for s in source.metadata[RSI]['states']}
    ids = ['CMU3DMapAreaPower'+d for d in DIRS]
    for direction,uid in enumerate(ids):
        locked = source.frame(RSI,'apcox-1',direction)
        unlocked = source.frame(RSI,'apcox-0',direction)
        assert Image.alpha_composite(unlocked,locked).tobytes() == Image.alpha_composite(locked,locked).tobytes()
        poses = {}
        for state in (*DISPLAYS,*SERVICE):
            delays = states[state].get('delays',[[1]]*4)[direction]
            frames = [frame(pool,lights,source,direction,state,i) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        yield dict(type='cmu3DModel',id=uid,label='Area power controller '+DIRS[direction],
                   sourcePrototypes=REFS if direction==0 else [],referencePrototype='CMApc',
                   status='draft',referenceRsi=RSI,referenceState=DISPLAYS[0],
                   sourceDirections=4,referenceDirection=direction,directionalModels=ids,
                   useEntityRotation=True,sourceSpriteOffset='0,0',parts=poses[DISPLAYS[0]]['frames'][0]['parts'],
                   spriteStates=poses,description='See SOURCES_MAP_AREA_POWER.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('AreaPower',40420,40649,check)
    lights=FixtureSurfaces('AreaPowerLamps',40910,41149,check)
    entries=list(models(pool,lights))
    pool.finish()
    lights.finish()
    export_batch(MODEL,'author_map_area_power.py',entries,check)
