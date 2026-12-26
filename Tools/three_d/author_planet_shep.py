"""Paired Shepherd's Pride trunks and independently fading crowns."""
import argparse
import json
import re

from PIL import Image
import yaml
import build_models as bm
import inventory
from author_planet_terrain_flora import RESOURCES, emit, patch
from planet_shep import PROTOTYPE, RSI, tree_key, pairs

ART = bm.WORLD_SOURCE / 'planet_shep_art.yml'
MODELS = bm.WORLD_SOURCE / 'planet_shep_trees.yml'
FOLDER = RESOURCES / 'Textures/CMU14/ThreeD/PlanetShep'


def generate(check):
    source = RESOURCES / 'Prototypes/CMU14/Entities/Structures/Flora/Trees/trees.yml'
    definition = next(e for e in inventory.load_yaml(source.read_text()) if e['id'] == PROTOTYPE)
    components = inventory.component_map(definition)
    pool = pairs(components['Sprite'], components['RandomSprite']['available'])
    assert pool and len(pool) == 72 and len(set(pool)) == 32
    assert components['RMCSpriteFade']['fadeLayers'] == ['foliage']
    rsi = bm.resource_file(RSI)
    meta = json.loads((rsi/'meta.json').read_bytes())
    assert meta['size'] == dict(x=128,y=160)
    occupied = {int(i) for f in bm.WORLD_SOURCE.parent.rglob('*.yml') if f != ART
                for i in re.findall(rb'(?m)^\s*atlasIndex:\s*(\d+)',f.read_bytes())}
    models, art, layers = [], [], {}
    for state in sorted({s for pair in pool for s in pair}, key=lambda s:(s.startswith('foliage'),s)):
        assert {'name':state} in meta['states']
        image = Image.open(rsi/(state+'.png')).convert('RGBA')
        assert image.size == (128,160) and set(image.getchannel('A').tobytes()) <= {0,255}
        # Move the two layers together so each tree rests on its lowest painted trunk texel.
        if state != 'foliage00':
            trunk = 'trunk'+state[-3:-1] if state.startswith('foliage') else state
            foot = Image.open(rsi/(trunk+'.png')).convert('RGBA').getbbox()[3]
            assert image.getbbox()[3] <= foot
            placed = Image.new('RGBA',image.size)
            placed.paste(image,(0,160-foot))
            image = placed
        parts = layers[state] = []
        leaves = state.startswith('foliage')
        for y in range(5):
            for x in range(4):
                tile = image.crop((32*x,32*y,32*x+32,32*y+32))
                if not tile.getbbox():
                    continue
                # Partition bright leaves and shaded branches. No overpaint when fading.
                bands = [Image.new('RGBA', (32,32)) for _ in range(2)]
                colors = sorted(sum(p[:3]) for p in (tile.getpixel((i,j)) for j in range(32) for i in range(32)) if p[3])
                mid = colors[len(colors)//2]
                for j in range(32):
                    for i in range(32):
                        p = tile.getpixel((i,j))
                        if p[3]:
                            bands[int(sum(p[:3]) > mid)].putpixel((i,j),p)
                for bright,band in enumerate(bands):
                    if not band.getbbox():
                        continue
                    slot = 25000+len(art)
                    if slot in occupied or slot >= 26000:
                        raise ValueError(f'Unavailable Shepherd tree slot {slot}')
                    surface = f'CMU3DShepSurface{slot}'
                    file = FOLDER/(surface+'.png')
                    emit(file,bm.surfaces.png_bytes(band),check)
                    art.append(dict(type='cmu3DSurface',id=surface,atlasIndex=slot,
                                    texture='/'+file.relative_to(RESOURCES).as_posix()))
                    if leaves:
                        depth = .54 - .10*abs(x-1.5) - .07*abs(y-2)
                        front = -depth - .085*bright
                        back = -.21
                    else:
                        depth = .22 - .065*abs(x-1.5) - .019*(4-y)
                        front,back = -depth-.035*bright,depth
                    parts.append(patch(f'{state} {x} {y} {bright}',(x-2,front,4-y),(x-1,back,5-y),
                                       surface,'XZ','#FFFFFF'))
        assert bool(parts) == (state!='foliage00')
    for body,foliage in sorted(set(pool)):
        layer,state = tree_key(body,foliage)
        models.append(dict(type='cmu3DModel',id='CMU3DShep'+state.capitalize(),status='draft',
                           label=f'Shepherd tree {body} {foliage}',sourcePrototypes=[],
                           referencePrototype=PROTOTYPE,referenceRsi=RSI,referenceState=state,
                           randomSpritePrototypes=[PROTOTYPE],randomSpriteLayer=layer,sourceDirections=1,
                           description='Original paired tree layers. Depth and branch relief inferred from shading.',
                           parts=layers[body]+layers[foliage]))
    emit(ART,yaml.safe_dump(art,sort_keys=False).encode(),check)
    emit(MODELS,yaml.safe_dump(models,sort_keys=False).encode(),check)
    emit(FOLDER/'LICENSE.txt',f"{RSI} ({meta['license']})\n{meta['copyright']}\n".encode(),check)
    bm.surfaces.load_surfaces.cache_clear()
    for m in models:
        emit(bm.OUTPUT/(m['id']+'.glb'),bm.glb_bytes(bm.validate_model(m)),check)
    print(len(models),len(art),max(len(m['parts']) for m in models))


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--check',action='store_true')
    generate(args.parse_args().check)
