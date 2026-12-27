"""Reconstruct static dropship hull pieces from the alpha footprint of their original tile art."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from PIL import Image, ImageFilter, ImageOps
import yaml

import build_models as bm
from inventory import Resolver, component_map, load_prototypes
from author_colony_glazing import color_blocks

ROOT = bm.ROOT
OUTPUT = bm.WORLD_SOURCE / 'colony_architecture_ship_hulls.yml'
NOTE = ROOT / 'Content.CMU/Resources/Models/CMU14/Garrison/SOURCES_COLONY_SHIP_HULLS.md'


def box(label, low, high, rgb, **more):
    def vector(values):
        return ', '.join(f'{v:.6f}'.rstrip('0').rstrip('.') for v in values)
    return dict(label=label, min=vector(low), max=vector(high), color=rgb, **more)


def hull_parts(image, surface):
    # The hull skin uses the exporter's 0.5 mask cutoff. Opaque geometry
    # under fainter antialias pixels would fill the cutout from below.
    mask = image.getchannel('A').point(lambda a: 255 if a >= 128 else 0)
    # Extend all four edges so internal boundaries between whole tile sections
    # retain their full size. Recess the underbody only beside actual clear pixels.
    padded = ImageOps.expand(mask, 1)
    for edge, rect, xy in [(mask, (0,0,32,1), (1,0)), (mask,(0,31,32,32),(1,33)),
                           (mask,(0,0,1,32),(0,1)), (mask,(31,0,32,32),(33,1))]:
        padded.paste(edge.crop(rect), xy)
    for x in (0, 33):
        for y in (0, 33):
            padded.putpixel((x, y), mask.getpixel((0 if x == 0 else 31, 0 if y == 0 else 31)))
    inset = padded.filter(ImageFilter.MinFilter(3)).crop((1,1,33,33))
    # A narrow rib continues to ground even when its whole width is one pixel.
    if not inset.getbbox():
        inset = mask
    parts = []
    for layer, silhouette, z0, z1 in [('hull shell', inset, 0, 2.40), ('outer armor lip', mask, 2.40, 2.73)]:
        shape = Image.new('RGBA', (32,32), 'white')
        shape.putalpha(silhouette)
        verified = Image.new('L', (32,32))
        for l,t,r,b,_ in color_blocks(shape):
            verified.paste(255,(l,t,r,b))
            patch = image.crop((l,t,r,b))
            color = max((n, rgba[:3]) for n,rgba in patch.getcolors(1024) if rgba[3] >= 128)[1]
            parts.append(box(f'{layer} {l}.{t}', (l/32-.5,.5-b/32,z0),(r/32-.5,.5-t/32,z1),
                             '#%02X%02X%02X' % color))
        assert verified.tobytes() == silhouette.tobytes()
    parts.append(box('original hull skin',(-.5,-.5,2.73),(.5,.5,2.75),'#FFFFFF',surface=surface,surfaceAxis='XY'))
    return parts


def main(check):
    placed = set()
    for path in (ROOT/'Content.CMU/Resources/Maps').rglob('*.yml'):
        placed.update(x.decode().strip().strip('"\'') for x in re.findall(rb'(?m)^- proto:[ \t]*([^\r\n]*)',path.read_bytes()))
    kinds, _, _ = load_prototypes(ROOT, include_art=False)
    resolver = Resolver(kinds['entity'])
    used, previous, bound, other_models = set(), {}, set(), set()
    for path in sorted(bm.WORLD_SOURCE.glob('*.yml')):
        for row in yaml.load(path.read_text(encoding='utf-8-sig'),Loader=yaml.CSafeLoader):
            if row['type'] == 'cmu3DSurface':
                used.add(row['atlasIndex'])
                if path == OUTPUT:
                    previous[row['id']] = row['atlasIndex']
            if path != OUTPUT:
                bound.update(row.get('sourcePrototypes', []))
                if row['type'] == 'cmu3DModel':
                    other_models.add(row['id'])
    free = iter(i for i in range(6000,7000) if i not in used)
    models, surfaces, metas, skipped = [], {}, {}, Counter()
    for uid in sorted(placed - bound):
        source = kinds['entity'].get(uid, {}).get('_source','')
        if not (uid=='CMWallShuttleBlack' or uid.startswith('CMUYautjaStructureHunterShuttle') or any(path in source.lower() for path in
                ('/structures/dropships/', '/vehicles/dropships/mohawk/'))):
            continue
        proto = resolver.resolve(uid)
        plating = ('CMUMohawkDecoration' in proto['_ancestors'] and
                   proto.get('name') in ('outer hull plating', 'dropship hull plating'))
        if not plating and 'CMBaseWallInvincible' not in proto['_ancestors']:
            continue
        c = component_map(proto)
        if {'Door','IconSmooth','GenericVisualizer','RandomSprite','AnimationPlayer'}.intersection(c):
            skipped['dynamic or smoothed appearance'] += 1
            continue
        s = c['Sprite']
        layers = s.get('layers',[])
        state = s.get('state')
        if layers:
            if len(layers)!=1 or set(layers[0]) != {'state'}:
                skipped['composite sprite'] += 1
                continue
            state = layers[0]['state']
        if type(state) is int:
            state = str(state)
        if not isinstance(state,str) or not state or s.get('offset','0,0').replace(' ','') != '0,0' or set(s)-{
            'type','sprite','state','layers','drawdepth','offset','noRot'}:
            skipped['unsupported sprite transform or style'] += 1
            continue
        rsi = s['sprite']
        folder = bm.resource_file(rsi)
        if rsi not in metas:
            meta = json.loads((folder/'meta.json').read_text(encoding='utf-8-sig'))
            metas[rsi] = meta, {row['name']:row for row in meta['states']}
        meta, states = metas[rsi]
        desc = states.get(state,{})
        directions = desc.get('directions',1)
        if state not in states or directions not in (1,4,8) or 'delays' in desc or meta['size']!={'x':32,'y':32}:
            skipped['animated or different size'] += 1
            continue
        with Image.open(folder/(state+'.png')) as raw:
            sheet = raw.convert('RGBA')
        columns = sheet.width // 32
        frames = [sheet.crop((32*(d%columns),32*(d//columns),32*(d%columns+1),32*(d//columns+1)))
                  for d in range(directions)]
        if not all(im.getbbox() for im in frames):
            skipped['fully transparent source frame'] += 1
            continue
        basename = 'CMU3DShipHull' + re.sub(r'[^A-Za-z0-9_]', lambda m: f'_u{ord(m[0]):04X}_', uid)
        names = [basename + suffix for suffix in ('','North','East','West','SouthEast','SouthWest','NorthEast','NorthWest')[:directions]]
        prepared = []
        for direction,image in enumerate(frames):
            texture = f'/Textures/{rsi}/{state}.png'
            if directions == 1:
                art = 'CMU3DShipHullSkin' + sha256(texture.encode()).hexdigest()[:16]
            else:
                art = 'CMU3DShipHullFrame' + sha256(image.tobytes()).hexdigest()[:16]
            assembly = hull_parts(image, art)
            if plating:
                assembly = [p for p in assembly if not p['label'].startswith('hull shell')]
            if len(assembly)>128:
                break
            if sheet.size != (32,32):
                texture = f'/Textures/CMU14/ThreeD/ShipHullFrames/{art}.png'
            prepared.append((direction,image,texture,art,assembly))
        if len(prepared)!=directions:
            skipped['footprint exceeds solid part limit'] += 1
            continue
        for direction,image,texture,art,assembly in prepared:
            if art not in surfaces:
                if sheet.size != (32,32):
                    dest = ROOT / 'Content.CMU/Resources' / texture.lstrip('/')
                    if check:
                        with Image.open(dest) as stored:
                            assert stored.convert('RGBA').tobytes() == image.tobytes()
                    else:
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        image.save(dest)
                index = previous[art] if art in previous else next(free)
                surfaces[art] = dict(type='cmu3DSurface',id=art,atlasIndex=index,texture=texture)
            model = dict(type='cmu3DModel',id=names[direction],label=proto.get('name', uid)+' hull section',
                status='draft',sourcePrototypes=[uid] if direction==0 else [],referencePrototype=uid,
                referenceRsi=rsi,referenceState=state,sourceDirections=directions,useEntityRotation=not s.get('noRot',False),
                description='Original exterior hull skin over a solid shell that follows its source alpha footprint. '
                            'The shell is recessed below its outer armor lip. Vertical profile is inferred. '
                            'See SOURCES_COLONY_SHIP_HULLS.md.',parts=assembly)
            if directions > 1:
                model.update(referenceDirection=direction,directionalModels=names,yawOffset=(0,-180,-90,90,-45,45,-135,135)[direction])
            models.append(model)
    for model in models:
        uid = model['id']
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', uid) or uid in other_models:
            raise ValueError(f'Invalid or duplicate hull model ID: {uid}')
        other_models.add(uid)
    data = yaml.safe_dump([*models,*surfaces.values()],sort_keys=False,width=110).encode('utf-8')
    if check:
        assert data == OUTPUT.read_bytes()
    else:
        OUTPUT.write_bytes(data)
    credits = [f"- `{rsi}` — {meta['license']}. {meta['copyright']}" for rsi,(meta,_) in sorted(metas.items())]
    license_path = ROOT / 'Content.CMU/Resources/Textures/CMU14/ThreeD/ShipHullFrames/LICENSE.txt'
    license_text = 'Original RSI credits for cropped hull frame surfaces.\n\n' + '\n'.join(credits) + '\n'
    if check:
        assert license_path.read_text(encoding='utf-8') == license_text
    else:
        license_path.write_text(license_text, encoding='utf-8')
    note = ('# Dropship hull sections\n\nThe source states are separate pieces of continuous exterior mosaics. '
            'Each static assembly reuses the original 32×32 frame as its skin. Its solid lip follows the pixel '
            'runs with alpha at or above the export cutoff of 128. The underbody is recessed by one source pixel at exposed edges. Runs touching an '
            'adjacent tile continue to the boundary. Decorative outer plating has a lip and skin only.'
            ' The common 2.75-tile upper height and side depths are inferred. '
            'Each exact prototype and source state is listed in the model file.\n\n## Original credits\n\n'
            + '\n'.join(credits)+'\n')
    if check:
        assert NOTE.read_text(encoding='utf-8') == note
    else:
        NOTE.write_text(note,encoding='utf-8')
    bm.surfaces.load_surfaces.cache_clear()
    checked = bm.load_models(OUTPUT)
    for m in checked:
        assert bm.glb_bytes(m)[:4]==b'glTF'
    print(f'{len(checked)} hull models, {len(surfaces)} original skin surfaces, exceptions {dict(skipped)}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    main(parser.parse_args().check)
