"""Export the Hunter ship's pinned platforms and deck overlays from their placed RSI frames."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes
from hunter_deck_order import compare, order_models

PLATFORMS = 'CMU14/HunterShip/obj/structures/props/platforms.rsi'
FLOORS = 'CMU14/Yautja/Structures/hunter_floors.rsi'
MARKINGS = 'CMU14/HunterShip/effects/32x32-hunter_effects.rsi'
OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_hunter_deck.yml'
ART = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/HunterDeck'
DIRECTIONS = ('South', 'North', 'East', 'West', 'SouthEast', 'SouthWest', 'NorthEast', 'NorthWest')


def footprints(im):
    rects = list(opaque_rects(im))
    if len(rects) <= 128:
        return [(l,t,r,b,crop,0,1) for l,t,r,b,crop in rects]
    # Woven grating. Span complete parallel bars at two levels so crossings
    # never have coincident faces. Both levels carry their own original pixels.
    result = []
    for transpose in (False, True):
        src = im.transpose(Image.Transpose.TRANSPOSE) if transpose else im
        mask = Image.new('RGBA', src.size)
        for y in range(src.height):
            if src.crop((0,y,src.width,y+1)).getchannel('A').getextrema()[0] > 0:
                mask.paste('white', (0,y,src.width,y+1))
        if transpose:
            mask = mask.transpose(Image.Transpose.TRANSPOSE)
        for l,t,r,b,_ in opaque_rects(mask):
            result.append((l,t,r,b,im.crop((l,t,r,b)),0 if transpose else .5,.5 if transpose else 1))
    assert 0 < len(result) <= 128
    return result


def main():
    kinds,_,_ = load_prototypes(bm.ROOT, include_art=False)
    resolver = Resolver(kinds['entity'])
    placed = Counter()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        for group in re.split(rb'(?m)^- proto: ', path.read_bytes())[1:]:
            raw,_,body = group.partition(b'\n')
            name = raw.decode().strip().strip('"')
            if name.startswith('CMUHunterShip'):
                placed[name] += body.count(b'\n  - uid: ')
    occupied, previous, bound = set(), {}, set()
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        for row in yaml.load(path.read_text(encoding='utf-8-sig'), Loader=yaml.CSafeLoader):
            if row['type'] == 'cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path == OUTPUT:
                    previous[row['id']] = row['atlasIndex']
            if path != OUTPUT:
                bound.update(row.get('sourcePrototypes', []))
    slots = iter(i for i in range(12000,20480) if i not in occupied)
    surfaces = {}
    ART.mkdir(parents=True, exist_ok=True)

    def surface(crop):
        uid = 'CMU3DHunterDeckArt'+sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:20]
        if uid not in surfaces:
            crop.save(ART/(uid+'.png'))
            surfaces[uid] = dict(type='cmu3DSurface', id=uid,
                atlasIndex=previous[uid] if uid in previous else next(slots),
                texture=f'/Textures/CMU14/ThreeD/HunterDeck/{uid}.png')
        return uid

    groups = defaultdict(list)
    for proto in sorted(placed.keys()-bound):
        if proto not in kinds['entity']:
            continue
        c = component_map(resolver.resolve(proto))
        s = c.get('Sprite', {})
        if s.get('sprite') not in (FLOORS, PLATFORMS, MARKINGS):
            continue
        if s['sprite'] == MARKINGS and 'PointLight' in c:
            assert s['layers'][0]['shader'] == 'unshaded'
            continue
        assert not {'PointLight','Appearance','IconSmooth','GenericVisualizer'}.intersection(c), proto
        assert s['enableOverrideDir'] and len(s['layers']) == 1, proto
        assert set(s['layers'][0]) == {'state'} and 'color' not in s, proto
        groups[s['sprite'],s['layers'][0]['state'],s['overrideDir'],s.get('offset','0,0'),s['noRot']].append(proto)

    models, credits, counts = [], set(), Counter()
    for (rsi,state,facing,offset,no_rotation), refs in groups.items():
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
        desc = next(s for s in meta['states'] if s['name'] == state)
        assert meta['size'] == {'x':32,'y':32} and 'delays' not in desc
        directions = desc.get('directions',1)
        d = DIRECTIONS.index(facing) if directions > 1 else 0
        assert d < directions, (state, facing, directions)
        sheet = Image.open(folder/(state+'.png')).convert('RGBA')
        x,y = 32*(d%(sheet.width//32)),32*(d//(sheet.width//32))
        im = sheet.crop((x,y,x+32,y+32))
        parts = []
        height = .012
        if rsi == PLATFORMS:
            height = 7/32
        elif any(k in state for k in ('grate','grille','catwalk')):
            height = .035
        elif rsi == MARKINGS:
            height = .045
        # North's 13px artwork consists of a 6px cap and a 7px painted fascia.
        if state == 'hunter_platform':
            north_x, north_y = (1%(sheet.width//32))*32, (1//(sheet.width//32))*32
            face = sheet.crop((north_x,north_y+6,north_x+32,north_y+13))
            if facing == 'North':
                im.paste((0,0,0,0),(0,6,32,32))
            l,t,r,b = im.getbbox()
            left,near,right,far = l/32-.5,.5-b/32,r/32-.5,.5-t/32
            z = height-.003
            inner = .001
            backing = [left,near,right,far]
            if facing == 'North':
                bounds = (left,near,right,near+inner)
                backing[1] += inner
            elif facing == 'South':
                bounds = (left,far-inner,right,far)
                backing[3] -= inner
            elif facing == 'West':
                bounds = (right-inner,near,right,far)
                backing[2] -= inner
            else:
                bounds = (left,near,left+inner,far)
                backing[0] += inner
            a,b,c,e = bounds
            axis = 'XZ' if facing in ('North','South') else 'YZ'
            parts.append(box('painted fascia',(a,b,0),(c,e,z),'#FFFFFF',surface=surface(face),surfaceAxis=axis))
            a,b,c,e = backing
            rgb = max(face.getcolors(256))[1][:3]
            parts.append(box('edge body',(a,b,0),(c,e,z),'#%02X%02X%02X'%rgb))
        composite = Image.new('RGBA',im.size)
        for l,t,r,b,crop,bottom,top in footprints(im):
            composite.paste(crop,(l,t))
            low = height-.003 if state == 'hunter_platform' else bottom*height
            parts.append(box(f'{state} {l}.{t}',(l/32-.5,.5-b/32,low),
                (r/32-.5,.5-t/32,top*height),'#FFFFFF',surface=surface(crop),surfaceAxis='XY'))
        assert composite.getchannel('A').tobytes() == im.getchannel('A').tobytes()
        assert Image.alpha_composite(Image.new('RGBA',im.size,'black'),composite).tobytes() == Image.alpha_composite(Image.new('RGBA',im.size,'black'),im).tobytes()
        assert 0 < len(parts) <= 128, (state, facing)
        models.append(dict(type='cmu3DModel', id='CMU3DHunterDeck'+refs[0],label=state+' '+facing,status='draft',
            sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=rsi,referenceState=state,
            referenceDirection=d,sourceDirections=directions,useEntityRotation=not no_rotation,groundOffset=offset,
            parts=parts,description='Pinned source frame and map-local offset. Raised platform height follows the seven painted fascia rows. Deck overlay relief is inferred.'))
        credits.add(f"{rsi}: {meta['license']}. {meta['copyright']}")
        counts[rsi] += sum(placed[ref] for ref in refs)
    textures = {uid:Image.open(ART/(uid+'.png')).convert('RGBA') for uid in surfaces}
    models = order_models(models,resolver,textures,surface)
    _,order_stats,_ = compare(models,resolver,textures)
    assert not (order_stats['incorrect centered'] or order_stats['incorrect offset']), order_stats
    print('Source-ordered intersections:',dict(order_stats))
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text('\n\n'.join(sorted(credits))+'\n',encoding='utf-8')
    print(dict(counts),len(models),'poses',sum(len(m['sourcePrototypes']) for m in models),'bindings',len(surfaces),'surfaces')


if __name__ == '__main__':
    main()
