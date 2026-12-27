"""Station tube fixtures with separate sockets, glass remnants and emissive pixels."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_station_tubes.yml'
RSI = 'Structures/Wallmounts/Lighting/light-tube.rsi'
REFS = ['Poweredlight','AlwaysPoweredWallLight','PoweredlightBlue','PoweredlightCyan',
        'AlwaysPoweredlightBlue','AlwaysPoweredlightRed']
DIRECTIONS = ('South','North','East','West')


def tubes(pool):
    src = Sources()
    ids = ['CMU3DMapStationTube'+direction for direction in DIRECTIONS]
    for direction, uid in enumerate(ids):
        sockets = src.frame(RSI,'empty',direction)
        x0,y0,x1,y1 = sockets.getbbox()
        y,x = np.indices((32,32))
        rail = (y==y0,y==y1-1,x==x0,x==x1-1)[direction]
        middle = (y==y0+2,y==y1-3,x==x0+2,x==x1-3)[direction]
        housing = np.asarray(sockets)[:,:,3] != 0
        intact = np.asarray(src.frame(RSI,'base',direction))[:,:,3] != 0
        emissive = np.asarray(src.frame(RSI,'glow',direction))[:,:,3] != 0
        assert np.array_equal(emissive, intact & ~housing)
        # The housing sits on the +Y collider side. At lamp height the five
        # audited backing walls recess their panel 0.022 tile from the boundary.
        reach = 1-.478
        shift = ((0,reach-(16-y0)/32),(0,-reach-(16-y1)/32),
                 (-reach-(x0-16)/32,0),(reach-(x1-16)/32,0))[direction]
        poses = {}
        for state in ('base','broken','burned','empty','glow'):
            img = src.frame(RSI,state,direction)
            if state == 'glow':
                img = Image.alpha_composite(src.frame(RSI,'base',direction),img)
            pixels = np.asarray(img)
            parts = []
            for label, mask, lower, upper in [
                    ('Mounting rail',rail,1.90,2.035), ('Socket',housing & ~rail,1.92,2.025),
                    ('Glass crown',~housing & middle,1.932,2.018), ('Glass edge',~housing & ~middle,1.95,2.00)]:
                selected = mask & (pixels[:,:,3] != 0)
                for color in np.unique(pixels[selected],axis=0):
                    ink = '#%02X%02X%02X' % tuple(color[:3])
                    region = selected & (pixels==color).all(axis=2)
                    luminous = state == 'glow' and label.startswith('Glass')
                    surface = None
                    if luminous:
                        row,col = np.argwhere(region)[0]
                        surface = pool.crop('Glass'+ink[1:],img,(col,row,col+1,row+1))
                    for rect,_ in rectangles(region):
                        p = box(label,rect,lower,upper,'#FFFFFF' if luminous else ink,surface)
                        if luminous:
                            p['unshaded'] = True
                        parts.append(p)
            # Solid constant-colour regions need no resampled texture for their
            # projection. The emissive swatches use the source colour on every face.
            plain = []
            for p in parts:
                if p.get('surface'):
                    with Image.open(pool.textures/(p['surface']+'.png')) as swatch:
                        ink = '#%02X%02X%02X' % swatch.getpixel((0,0))[:3]
                    plain.append({**p,'color':ink})
                    del plain[-1]['surface']
                else:
                    plain.append(p)
            verify_top_projection(pool,plain,pixels,state+DIRECTIONS[direction])
            for p in parts:
                for end in ('min','max'):
                    p[end][0] += shift[0]
                    p[end][1] += shift[1]
            poses[state] = dict(frames=[dict(parts=parts)],delays=[1])
        yield dict(type='cmu3DModel',id=uid,label='Station wall tube '+DIRECTIONS[direction],status='draft',
                   sourcePrototypes=REFS if direction==0 else [],referencePrototype='Poweredlight',
                   referenceRsi=RSI,referenceState='glow',sourceDirections=4,referenceDirection=direction,
                   sourceSpriteOffset='0,1',sourceSpriteRotates=True,useEntityRotation=True,
                   directionalModels=ids,yawOffset=RSI_YAW_OFFSET[direction],parts=poses['glow']['frames'][0]['parts'],
                   spriteStates=poses,description='Tube housing and replaceable lamp. See SOURCES_MAP_STATION_TUBES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('StationTubes',41620,41669,check)
    models = list(tubes(pool))
    pool.finish()
    export_batch(MODEL,'author_map_station_tubes.py',models,check)
