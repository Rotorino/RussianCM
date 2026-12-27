"""Source-backed server rack, electric heater and finned hot-water radiators."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch, RSI_YAW_OFFSET
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_utility_machinery.yml'
ATMOS = '_RMC14/Structures/atmos.rsi'
RACK = '_RMC14/Structures/Machines/AIStuff/telecommunication.rsi'
DIRECTIONS = ('South','North','East','West')


def sections(state, direction):
    y,x = np.indices((32,32))
    if state == 'rackframe':
        return [('Cable loom', x >= 26, .08,.14),
                ('Rack posts', (x < 9) | (x >= 23), -.32,.32),
                ('Top enclosure', y < 14, -.29,.31),
                ('Lower rails', (y >= 15) & ((y-15)%3 == 0), -.33,.28)]
    if state.startswith('sheater'):
        return [('Upper housing', y < 13, -.18,.26),
                ('Lower uprights', (x < 11) | (x >= 24), -.23,.23),
                ('Heater grille', ((x-12)%3 == 0) & (y < 28), -.21,.20),
                ('Lower sill', y >= 27, -.23,.24)]
    if direction < 2:
        return [('Valve and stem', x >= 26 if direction == 0 else x <= 5, -.04,.04),
                ('Cast fins', ((x-6)%3 < 2) & (x >= 6) & (x < 26), -.095,.095),
                ('Cross pipes', np.ones_like(x,bool), -.037,.037)]
    # End-on artwork is offset to the tile edge. The same seven cast sections
    # extend in depth. Two connecting pipes span the gaps between them.
    return [('End fin', np.ones_like(x,bool), -.315,-.282)]


def assembly(pool,image,prefix,state,direction,*,profiles=None,pixels_per_tile=None,backing=()):
    pixels = np.asarray(image)
    remaining = pixels[:,:,3] > 0
    reconstructed = np.zeros_like(pixels)
    parts = list(backing)
    radiator = state.startswith('radiator')
    scale = pixels_per_tile or (32 if radiator or state.startswith('sheater') else 19)
    bottom = image.getbbox()[3]
    layers = (profiles if profiles is not None else sections(state,direction)) + [('Inner chassis',np.ones_like(remaining),-.16,.22)]
    for label,mask,front,back in layers:
        used = remaining & mask
        if not used.any():
            continue
        remaining &= ~used
        selected = np.zeros_like(pixels)
        selected[used] = pixels[used]
        reconstructed[used] = pixels[used]
        region = Image.fromarray(selected)
        colors = pixels[used,:3]
        color = '#%02X%02X%02X' % tuple(np.median(colors,axis=0).astype(int))
        def bounds(rect,near,far):
            l,t,r,b = rect
            return [(l-16)/32,near,(bottom-b)/scale], [(r-16)/32,far,(bottom-t)/scale]
        # Translucent source pixels belong to the finish alone. An opaque
        # extrusion underneath them would erase the source transmission.
        solid = region.copy()
        solid.putalpha(region.getchannel('A').point(lambda alpha: 255 if alpha == 255 else 0))
        for rect in alpha_rectangles(solid):
            parts.append(part(label,*bounds(rect,front,back),color))
        if label == 'End fin':
            x0,_,x1,_ = region.getbbox()
            def inner_rectangles(top, bottom_row):
                crop_box = (x0+2,top,x1-1,bottom_row)
                for l,t,r,b in alpha_rectangles(region.crop(crop_box)):
                    yield l+x0+2,t+top,r+x0+2,b+top
            for rect in inner_rectangles(10,29):
                for n in range(1,7):
                    parts.append(part('Inner cast fin',*bounds(rect,front+n*.095,back+n*.095),color))
            for row in (18,25):
                for rect in inner_rectangles(row,row+2):
                    parts.append(part('Connecting pipe',*bounds(rect,back,back+.57),color))
        rect = region.getbbox()
        ink = pool.crop(prefix+label.replace(' ',''),region,rect)
        parts.append(part(label+' face',*bounds(rect,front-.001,front),'#FFFFFF',surface=ink,surfaceAxis='XZ'))
    assert np.array_equal(reconstructed[:,:,3],pixels[:,:,3])
    opaque = pixels[:,:,3] > 0
    assert np.array_equal(reconstructed[opaque],pixels[opaque])
    verify_front_projection(pool,parts,image,scale,prefix)
    return parts


def verify_front_projection(pool,parts,image,scale,prefix):
    # Composite every actual front face in depth order, including internal solids.
    # Reassembling the finish masks alone cannot detect protruding hidden geometry.
    pixels = np.asarray(image)
    opaque = pixels[:,:,3] > 0
    bottom = image.getbbox()[3]
    projection = Image.new('RGBA',image.size)
    for p in sorted(parts,key=lambda p:p['min'][1],reverse=True):
        lo,hi = p['min'],p['max']
        rect = (round(lo[0]*32+16),round(bottom-hi[2]*scale),
                round(hi[0]*32+16),round(bottom-lo[2]*scale))
        size = (rect[2]-rect[0], rect[3]-rect[1])
        if 'surface' in p:
            with Image.open(pool.textures/(p['surface']+'.png')) as tile:
                assert tile.size == size
                projection.alpha_composite(tile,rect[:2])
        else:
            projection.paste(p['color'],rect)
    projected = np.asarray(projection)
    assert np.array_equal(projected[:,:,3],pixels[:,:,3]) and np.array_equal(projected[opaque],pixels[opaque]), prefix


def machines(pool):
    source = Sources()
    for prototype,rsi,states,directions in (
            ('RMCTelecomServerRack',RACK,['rackframe'],1),
            ('RMCSpaceHeater',ATMOS,['sheater0','sheater1'],1),
            ('RMCRadiator',ATMOS,['radiator'],4),
            ('RMCRadiatorRed',ATMOS,['radiator-r'],4)):
        root = 'CMU3DMap'+prototype
        ids = [root+d for d in DIRECTIONS] if directions == 4 else [root]
        for direction,uid in enumerate(ids):
            poses = {}
            for state in states:
                source.frame(rsi,state,direction)
                meta = next(s for s in source.metadata[rsi]['states'] if s['name']==state)
                delays = meta.get('delays',[[1]]*directions)[direction]
                frames = []
                for f in range(len(delays)):
                    image = source.frame(rsi,state,direction,f)
                    prefix = prototype+state.replace('-','')+DIRECTIONS[direction]+str(f)
                    frames.append(dict(parts=assembly(pool,image,prefix,state,direction)))
                poses[state] = dict(frames=frames,delays=delays)
            model = dict(type='cmu3DModel',id=uid,label=prototype+' '+DIRECTIONS[direction],status='draft',
                         sourcePrototypes=[prototype] if direction == 0 else [],referencePrototype=prototype,
                         referenceRsi=rsi,referenceState=states[0],sourceDirections=directions,sourceSpriteOffset='0,0',
                         parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
                         description='Source-matched machinery. See SOURCES_MAP_UTILITY_MACHINERY.md.')
            if directions == 4:
                model.update(referenceDirection=direction,directionalModels=ids,yawOffset=RSI_YAW_OFFSET[direction])
            if rsi == RACK:
                model.update(sourceSpriteRotates=True,useEntityRotation=True)
            yield model


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('UtilityMachinery',40000,40129,check)
    models = list(machines(pool))
    pool.finish()
    export_batch(MODEL,'author_map_utility_machinery.py',models,check)
