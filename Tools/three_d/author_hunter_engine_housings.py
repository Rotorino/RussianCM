"""Build the five placed, direction-pinned Hunter shuttle engine casing assemblies."""
from collections import Counter
from hashlib import sha256
import json
import re

from PIL import Image
import yaml

import build_models as bm
from author_colony_glazing import color_blocks
from author_ship_hulls import box
from hunter_deck_order import compare, order_models
from inventory import Resolver, component_map, load_prototypes

RSI = 'CMU14/HunterShip/turf/shuttle.rsi'
OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_hunter_housings.yml'
ART = bm.ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/HunterHousings'


def elevation(state,x,y):
    if state == 'router':
        if 10 <= x < 22 and 10 <= y < 22:
            return .81
        if 4 <= x < 28 and 4 <= y < 28:
            return .57
        return .33
    if state == 'heater':
        if y >= 27:
            return .23
        return .79 if 8 <= x < 24 else .68
    assert state == 'propulsion'
    return .91 if y < 14 else .72 if y < 22 else .50 if y < 29 else .36


def main():
    placed = Counter()
    for path in (bm.ROOT/'Content.CMU/Resources/Maps/CMU14/Ships/HunterShip').glob('*.yml'):
        for group in re.split(rb'(?m)^- proto: ',path.read_bytes())[1:]:
            ref,_,body = group.partition(b'\n')
            if b'ShuttleEngine' in ref:
                placed[ref.decode().strip()] += body.count(b'\n  - uid: ')
                assert b'type: Sprite' not in body
    occupied,previous,bound = set(),{},set()
    for path in bm.WORLD_SOURCE.glob('*.yml'):
        for row in yaml.load(path.read_bytes(),Loader=yaml.CSafeLoader):
            if row['type']=='cmu3DSurface':
                occupied.add(row['atlasIndex'])
                if path==OUTPUT:
                    previous[row['id']]=row['atlasIndex']
            if path!=OUTPUT:
                bound.update(row.get('sourcePrototypes',[]))
    assert bound.isdisjoint(placed)
    slots = iter(i for i in range(13000,20480) if i not in occupied)
    resolver = Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    folder = bm.resource_file(RSI)
    meta = json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
    models,surfaces = [],{}
    ART.mkdir(parents=True,exist_ok=True)
    for ref in sorted(placed):
        c = component_map(resolver.resolve(ref))
        sprite = c['Sprite']
        assert (sprite['sprite']==RSI and c['Transform']['anchored'] and sprite['noRot']
                and sprite['enableOverrideDir'] and len(sprite['layers'])==1)
        assert 'WallLayer' in c['Fixtures']['fixtures']['fix1']['layer']
        assert not {'Appearance','PointLight','Thruster','IconSmooth'}.intersection(c)
        layer = sprite['layers'][0]
        state,tint = layer['state'],layer.get('color','#FFFFFF')
        assert {'name':state,'directions':4} in meta['states']
        d = ('South','North').index(sprite['overrideDir'])
        sheet = Image.open(folder/(state+'.png')).convert('RGBA')
        col,row = d%(sheet.width//32)*32,d//(sheet.width//32)*32
        frame = sheet.crop((col,row,col+32,row+32))
        zones = Image.new('RGBA',(32,32))
        for y in range(32):
            for x in range(32):
                if frame.getpixel((x,y))[3]:
                    u,v = (31-x,31-y) if d else (x,y)
                    zones.putpixel((x,y),(round(100*elevation(state,u,v)),0,0,255))
        parts = []
        check = Image.new('RGBA',(32,32))
        for l,t,r,b,zone in color_blocks(zones):
            crop = frame.crop((l,t,r,b))
            art = 'CMU3DHunterCasingSkin'+sha256(bytes(crop.size)+crop.tobytes()).hexdigest()[:20]
            if art not in surfaces:
                crop.save(ART/(art+'.png'))
                surfaces[art] = dict(type='cmu3DSurface',id=art,
                    atlasIndex=previous[art] if art in previous else next(slots),
                    texture=f'/Textures/CMU14/ThreeD/HunterHousings/{art}.png')
            parts.append(box(f'{state} {l}.{t}',(l/32-.5,.5-b/32,0),(r/32-.5,.5-t/32,zone[0]/100),
                             tint,surface=art,surfaceAxis='XY'))
            check.paste(crop,(l,t))
        assert Image.alpha_composite(Image.new('RGBA',(32,32),'black'),check).tobytes() == Image.alpha_composite(Image.new('RGBA',(32,32),'black'),frame).tobytes()
        assert check.getchannel('A').tobytes()==frame.getchannel('A').tobytes() and 0 < len(parts)<=128
        models.append(dict(type='cmu3DModel',id='CMU3DCasing'+ref,label='Hunter shuttle '+state,
            status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=RSI,referenceState=state,
            referenceDirection=d,sourceDirections=4,referenceTint=tint,useEntityRotation=False,
            groundOffset=sprite.get('offset','0,0'),parts=parts,
            description='Anchored WallLayer casing. The source frame, layer tint and placement offset are retained. '
                        'Casing, connector and nozzle heights are inferred from their painted outlines.'))
    textures = {uid:Image.open(ART/(uid+'.png')).convert('RGBA') for uid in surfaces}
    # No casing straddles an ordering seam after its source-ranked lift.
    def unexpected_split(crop):
        raise ValueError('The new casing pose requires source row splitting')
    models = order_models(models,resolver,textures,unexpected_split)
    deck = yaml.load((bm.WORLD_SOURCE/'colony_architecture_hunter_deck.yml').read_bytes(),Loader=yaml.CSafeLoader)
    for r in deck:
        if r['type']=='cmu3DSurface':
            textures[r['id']] = Image.open(bm.resource_file(r['texture'])).convert('RGBA')
    _,stats,_ = compare([*deck,*models],resolver,textures)
    assert not (stats['incorrect centered'] or stats['incorrect offset']), stats
    print('Combined Hunter deck and casing order:',stats)
    OUTPUT.write_text(yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110),encoding='utf-8')
    (ART/'LICENSE.txt').write_text(f"{RSI}: {meta['license']}. {meta['copyright']}\n",encoding='utf-8')
    print(len(models),'casing poses;',sum(placed.values()),'placements;',len(surfaces),'source crops')


if __name__=='__main__':
    main()
