"""Compose the three source cabinet layers and retain the wall-side mount."""
import argparse

from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces
from fire_cabinet_states import FAMILIES, DIRECTIONS, model_id

MODEL = bm.WORLD_SOURCE / 'cmu_map_fire_cabinets.yml'


def assembly(pool, family, source, direction, filled, door):
    rsi, _, _, _ = FAMILIES[family]
    images = {s:source.frame(rsi,s,direction) for s in ('frame','extinguisher',door)}
    # The four-direction RSI paints the other three views turned within the tile.
    # Restore upright cabinet-local art before the wall placement rotates it.
    turn = (None,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_270,Image.Transpose.ROTATE_90)[direction]
    if turn is not None:
        images = {s:im.transpose(turn) for s,im in images.items()}
    l,t,r,b = images['frame'].getbbox()
    center = (l+r)/2
    height = .94/(b-t)
    width = .4/(r-l)
    parts = []
    rebuilt = Image.new('RGBA',(32,32))
    expected = rebuilt.copy()
    for state in ('frame', *(['extinguisher'] if filled else []), door):
        im = images[state]
        expected = Image.alpha_composite(expected,im)
        layer = Image.new('RGBA',im.size)
        for rect in alpha_rectangles(im):
            layer.paste(im.crop(rect),rect[:2])
        rebuilt = Image.alpha_composite(rebuilt,layer)
        rect = im.getbbox()
        if rect is None:
            continue
        def bounds(rect,front,rear):
            x0,y0,x1,y1 = rect
            return [(x0-center)*width,front,.84+(b-y1)*height],[(x1-center)*width,rear,.84+(b-y0)*height]
        key = family+DIRECTIONS[direction]+state.title()
        finish = pool.crop(key,im,rect)
        if state == 'frame':
            # Separate back and sides leave a physical recess for the cylinder.
            for solid in alpha_rectangles(im):
                parts.append(part('Back pan',*bounds(solid,-.525,-.502),'#424746'))
            for i,side in enumerate(((l,t,l+1,b),(r-1,t,r,b),(l+1,t,r-1,t+1),(l+1,b-1,r-1,b))):
                segment = im.crop(side)
                for a,c,e,f in alpha_rectangles(segment):
                    solid = (a+side[0],c+side[1],e+side[0],f+side[1])
                    parts.append(part('Case rim',*bounds(solid,-.625,-.525),'#5B605F'))
                if segment.getbbox():
                    ink = pool.crop(key+'Rim'+str(i),im,side)
                    parts.append(part('Rim finish',*bounds(side,-.626,-.625),'#FFFFFF',surface=ink,surfaceAxis='XZ'))
            face = -.527
        elif state == 'extinguisher':
            for solid in alpha_rectangles(im):
                parts.append(part('Extinguisher body',*bounds(solid,-.627,-.536),'#91352D'))
            face = -.628
        else:
            # Keep glass pixels translucent. Extruding the full alpha mask
            # would leave an opaque slab behind the window.
            opaque = im.copy()
            opaque.putalpha(im.getchannel('A').point(lambda a: 255 if a==255 else 0))
            face = -.72 if door=='open' else -.633
            for solid in alpha_rectangles(opaque):
                parts.append(part('Door frame',*bounds(solid,face+.002,-.626),'#636663'))
        parts.append(part(state.title()+' finish',*bounds(rect,face-.001,face),'#FFFFFF',
                          surface=finish,surfaceAxis='XZ'))
    assert rebuilt.tobytes() == expected.tobytes()
    projection = Image.new('RGBA',expected.size)
    for p in sorted(parts,key=lambda p:p['min'][1],reverse=True):
        lo,hi = p['min'],p['max']
        rect = (round(lo[0]/width+center),round(b-(hi[2]-.84)/height),
                round(hi[0]/width+center),round(b-(lo[2]-.84)/height))
        if 'surface' in p:
            with Image.open(pool.textures/(p['surface']+'.png')) as tile:
                projection.alpha_composite(tile,rect[:2])
        else:
            projection.paste(p['color'],rect)
    assert projection.tobytes() == expected.tobytes(), (family,direction,filled,door)
    return parts


def models(pool):
    source = Sources()
    for family,(rsi,directions,offset,bindings) in FAMILIES.items():
        for filled in (False,True):
            for door in ('closed','open'):
                ids = [model_id(family,filled,door,d) for d in range(directions)]
                for d,uid in enumerate(ids):
                    refs = [p for p,pose in bindings.items() if pose==(filled,door)] if d==0 else []
                    parts = assembly(pool,family,source,d,filled,door)
                    model = dict(type='cmu3DModel',id=uid,label=f'{family} extinguisher cabinet / {door}',
                                 status='draft',sourcePrototypes=refs,referencePrototype=next(iter(bindings)),
                                 referenceRsi=rsi,referenceState=door,sourceDirections=directions,
                                 sourceSpriteOffset=offset,useEntityRotation=True,wallMounted=True,
                                 parts=parts,spriteStates={door:dict(delays=[1],frames=[dict(parts=parts)])},
                                 description='See SOURCES_MAP_FIRE_CABINETS.md.')
                    if directions==4:
                        model.update(referenceDirection=d,directionalModels=ids)
                    yield model


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('FireCabinets',40130,40209,check)
    entries=list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_fire_cabinets.py',entries,check)
