"""CM burial receptacles, with separate lids, interiors and engraved front panels."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_coffins.yml'
FAMILIES = {'CMCoffin':'standard', 'CMCoffinMarine':'marine', 'CMCoffinPred':'pred'}


def assembly(pool, image, family, state):
    # In this source projection 24 vertical pixels span one tile in either
    # depth or elevation. A 32-pixel horizontal span is one tile in width.
    alien = family == 'pred'
    bottom, seam, back = (32, 23, 12) if alien else (31, 24, 13)
    height = (bottom-seam)/24
    front = -(seam-back)/48
    rear = -front
    parts = []
    rebuilt = Image.new('RGBA', image.size)
    opaque = np.array(image)[:,:,3] != 0

    def section(name, region, axis, plane, thickness):
        l,t,r,b = region
        mask = np.zeros((32,32), dtype=bool)
        mask[t:b,l:r] = opaque[t:b,l:r]
        for index, (rect, _) in enumerate(rectangles(mask)):
            x0,y0,x1,y1 = rect
            left, right = (x0-16)/32, (x1-16)/32
            if axis == 'XY':
                near, far = front+(bottom-y1)/24-plane, front+(bottom-y0)/24-plane
                low, high = [left,near,plane-thickness], [right,far,plane]
            else:
                low = [left,plane,(bottom-y1)/24-(plane-front)]
                high = [right,plane+thickness,(bottom-y0)/24-(plane-front)]
            # The solid and its thin facing have separate finishes so the
            # visible print does not repeat on the unseen parallel face.
            color = '#%02X%02X%02X' % image.getpixel((x0,y0))[:3]
            parts.append(part(name,low,high,color))
            face_low, face_high = low.copy(), high.copy()
            if axis == 'XY':
                face_low[2] = high[2]-.001
                parts[-1]['max'] = [*high[:2],face_low[2]]
            else:
                face_high[1] = low[1]+.001
                parts[-1]['min'] = [low[0],face_high[1],low[2]]
            ink = pool.crop(family.title()+state.title()+name.replace(' ','')+str(index),image,rect)
            parts.append(part(name+' finish',face_low,face_high,'#FFFFFF',surface=ink,surfaceAxis=axis))
            rebuilt.paste(image.crop(rect),rect[:2])

    section('Front panel',(0,seam,32,bottom),'XZ',front-.003,.012)
    if state == 'closed':
        section('Raised lid',(0,back,32,seam),'XY',height,height)
    else:
        if not alien:
            section('Upright lid',(0,0,32,back),'XZ',rear,.015)
        left,right = (2,30) if alien else (3,29)
        section('Back rim',(0,back,32,back+1),'XY',height,height)
        section('Left rail',(0,back+1,left,seam-1),'XY',height,height)
        section('Right rail',(right,back+1,32,seam-1),'XY',height,height)
        section('Front rim',(0,seam-1,32,seam),'XY',height,height)
        section('Inside back',(left,back+1,right,back+4),'XZ',rear-1/24-.003,.012)
        section('Lining',(left,back+4,right,seam-1),'XY',height-3/24,height-3/24)
        # Extend the bed beneath the front rim to close the interior in side views.
        parts.append(part('Bed under front rim',[(left-16)/32,front,0],
                          [(right-16)/32,front+4/24,height-3/24],
                          '#%02X%02X%02X'%image.getpixel((left,seam-2))[:3]))
    assert np.array_equal(np.asarray(rebuilt)[opaque], np.asarray(image)[opaque])
    assert rebuilt.getchannel('A').tobytes() == image.getchannel('A').tobytes()
    verify_projection(pool, parts, image, bottom, front)
    return parts


def verify_projection(pool, parts, source, bottom, front):
    # Each pixel ray has fixed X and fixed Y+Z. The nearest intersection
    # has the lowest Y. Sample the actual top/front finishes and solid boxes.
    projected = Image.new('RGBA',source.size)
    depth = np.full((32,32),np.inf)
    for p in parts:
        x0,y0,z0 = p['min']
        x1,y1,z1 = p['max']
        tile = None
        if 'surface' in p:
            with Image.open(pool.textures/(p['surface']+'.png')) as texture:
                tile = texture.convert('RGBA')
        for row in range(32):
            diagonal = front+(bottom-row-.5)/24
            y = max(y0,diagonal-z1)
            if y > min(y1,diagonal-z0)+1e-8:
                continue
            axis = 'XZ' if y <= y0+1e-8 else 'XY'
            for col in range(round(16+32*x0),round(16+32*x1)):
                if y > depth[row,col]+1e-8:
                    continue
                color = p['color']
                if tile and axis == p['surfaceAxis']:
                    v = (z1-diagonal+y)/(z1-z0) if axis == 'XZ' else (y1-y)/(y1-y0)
                    uv = (col-round(16+32*x0), min(tile.height-1,max(0,int(v*tile.height))))
                    color = tile.getpixel(uv)
                projected.paste(color,(col,row,col+1,row+1))
                depth[row,col] = y
    a,b = np.asarray(projected),np.asarray(source)
    differences = np.any(a != b,axis=2) & ((a[:,:,3] != 0) | (b[:,:,3] != 0))
    assert not differences.any(), (len(parts),np.argwhere(differences)[:8].tolist())


def coffins(pool):
    source = Sources()
    for prototype, family in FAMILIES.items():
        rsi = f'_RMC14/Structures/Storage/Coffins/{family}.rsi'
        base = source.frame(rsi,'closed')
        states = {}
        for state in ('closed','open'):
            image = Image.alpha_composite(base,source.frame(rsi,state))
            states[state] = dict(frames=[dict(parts=assembly(pool,image,family,state))],delays=[1])
        yield dict(type='cmu3DModel',id='CMU3DMap'+prototype,label=prototype,status='draft',
                   sourcePrototypes=[prototype],referencePrototype=prototype,referenceRsi=rsi,
                   referenceState='closed',sourceDirections=1,sourceSpriteOffset='0,0',
                   parts=states['closed']['frames'][0]['parts'],spriteStates=states,
                   description='Source coffin surfaces and hinged or removable lid. See SOURCES_MAP_COFFINS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('Coffins',40722,40849,check)
    models = list(coffins(pool))
    pool.finish()
    export_batch(MODEL,'author_map_coffins.py',models,check)
