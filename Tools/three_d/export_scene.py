#!/usr/bin/env python3
"""Export a region or the full extent of a saved CMU scene to portable GLB.

Preserves model hierarchy, map positions and rotations, source IDs and draft
status. Unmapped sprites and runtime appearance are not modeled by this export.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import json
import math
from pathlib import Path
import struct
import sys
from functools import lru_cache
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_models import WORLD_SOURCE, encode_glb, glb_document, load_models, vector
from primitives import triangle_count
from inventory import resource_path, texture_reference
from surfaces import png_bytes

ROOT = Path(__file__).resolve().parent
MAX_PARTS = 200_000


def appearance_parts_key(parts):
    """Compare authored and validated parts across the scene JSON boundary."""
    normalized = []
    for part in parts:
        if not isinstance(part, dict):
            raise ValueError('Expected an appearance part')
        fields = part.copy()
        if fields.get('shape') == 'Box':
            del fields['shape']
        for angle in ('yaw', 'pitch'):
            value = fields.get(angle)
            if type(value) in (int, float) and value == 0:
                del fields[angle]
        normalized.append(fields)
    return json.dumps(normalized, sort_keys=True)


def texture_floor_tops(document, binary, palette, tile_offsets, parts, decal_offsets=None, composites=(), stain_frames=()):
    """Embed source tile frames and apply their whole-tile UVs to each slab or ramp top."""
    data = bytearray(binary)
    views, accessors = document['bufferViews'], document['accessors']

    def add_view(blob, target=None):
        view = {'buffer': 0, 'byteOffset': len(data), 'byteLength': len(blob)}
        if target:
            view['target'] = target
        views.append(view)
        data.extend(blob)
        data.extend(b'\0' * (-len(data) % 4))
        return len(views) - 1

    def accessor(blob, count, uv=False):
        accessors.append({'bufferView': add_view(blob, 34962 if uv else 34963),
                          'componentType': 5126 if uv else 5123, 'type': 'VEC2' if uv else 'SCALAR', 'count': count})
        return len(accessors) - 1

    def read(index, fmt):
        view = views[accessors[index]['bufferView']]
        start = view['byteOffset']
        return list(struct.iter_unpack(fmt, binary[start:start + view['byteLength']]))

    @lru_cache(None)
    def faces(normals_id, indices_id):
        normals = read(normals_id, '<3f')
        indices = [value for value, in read(indices_id, '<H')]
        top, sides = [], []
        for start in range(0, len(indices), 3):
            triangle = indices[start:start+3]
            (top if all(normals[i][1] > 0 for i in triangle) else sides).extend(triangle)
        return [accessor(struct.pack(f'<{len(group)}H', *group), len(group)) for group in (top, sides)]

    def texture(frame, name):
        images, textures = document.setdefault('images', []), document.setdefault('textures', [])
        document.setdefault('samplers', [{'magFilter': 9728, 'minFilter': 9728, 'wrapS': 33071, 'wrapT': 33071}])
        textures.append({'source': len(images), 'sampler': 0})
        images.append({'name': name, 'bufferView': add_view(png_bytes(frame)), 'mimeType': 'image/png'})
        return len(textures) - 1

    @lru_cache(None)
    def material(sprite, variant):
        path = resource_path(ROOT.parents[1], texture_reference(sprite))
        if path is None:
            return None
        with Image.open(path) as strip:
            if strip.height != 32 or not 0 <= variant < strip.width // 32:
                return None
            frame = strip.crop((32 * variant, 0, 32 * variant + 32, 32)).convert('RGBA')
        name = f'{sprite}#{variant}'
        return frame_material(frame,name)

    def frame_material(frame,name,tint=None,sides=True):
        paint = {'name': name, 'pbrMetallicRoughness': {'baseColorTexture': {'index': texture(frame, name)},
                                                        'metallicFactor': 0, 'roughnessFactor': 1}}
        if tint:
            from build_models import rgba
            paint["pbrMetallicRoughness"]["baseColorFactor"] = list(rgba(tint))
        alpha = frame.getchannel('A').histogram()
        if any(alpha[1:255]) or (tint and len(tint)==9 and not tint.endswith("FF")):
            paint['alphaMode'] = 'BLEND'
        elif alpha[0]:
            paint.update(alphaMode='MASK', alphaCutoff=.5)
        document['materials'].append(paint)
        mask = None
        if sides and paint.get('alphaMode'):
            white = Image.new('RGBA', frame.size, 'white')
            white.putalpha(frame.getchannel('A'))
            mask = texture(white, f'{name} slab opacity')
        return len(document['materials']) - 1, mask

    @lru_cache(None)
    def masked_slab(base, mask, paint):
        side = deepcopy(document['materials'][base])
        side['name'] = document['materials'][paint]['name'] + ' slab'
        side['pbrMetallicRoughness']['baseColorTexture'] = {'index': mask}
        if side.get('alphaMode') != 'BLEND':
            side['alphaMode'] = document['materials'][paint]['alphaMode']
        document['materials'].append(side)
        return len(document['materials']) - 1

    @lru_cache(None)
    def uv_for(position_id, bounds, yaw, flags):
        left, bottom, right, top = bounds
        c, s = math.cos(yaw), math.sin(yaw)
        coords = []
        for gx, _, gz in read(position_id, '<3f'):
            x, y = gx * (right-left), -gz * (top-bottom)
            u, v = (left+right)/2 + c*x-s*y, 1-((bottom+top)/2 + s*x+c*y)
            if flags >= 4:
                u = 1-u
            for _ in range(flags % 4):
                u, v = 1-v, u
            coords.extend((u, v))
        return accessor(struct.pack(f'<{len(coords)}f', *coords), len(coords)//2, uv=True)

    @lru_cache(None)
    def textured_mesh(mesh, paint, mask, uv, top_only=False):
        base = document['meshes'][mesh]['primitives'][0]
        top, sides = faces(base['attributes']['NORMAL'], base['indices'])
        side = {**base, 'indices': sides}
        if mask is not None:
            side.update(material=masked_slab(base['material'], mask, paint),
                        attributes={**base['attributes'], 'TEXCOORD_0': uv})
        document['meshes'].append({'primitives': [
            *([] if top_only else [side]),
            {**base, 'indices': top, 'material': paint, 'attributes': {**base['attributes'], 'TEXCOORD_0': uv}}]})
        return len(document['meshes']) - 1

    from planet_tile_edges import compose
    @lru_cache(None)
    def edge_material(key):
        return frame_material(compose(ROOT.parents[1],palette[key]["edgeComposition"]), "Tile transition "+key)
    @lru_cache(None)
    def glow_material(slot, variant, base):
        from planet_glow_lighting import emissive_image
        entry = palette[slot]
        if entry.get("edgeComposition"):
            albedo = compose(ROOT.parents[1], entry["edgeComposition"])
        else:
            path = resource_path(ROOT.parents[1], texture_reference(entry["sprite"]))
            with Image.open(path) as strip:
                albedo = strip.crop((variant*32, 0, (variant+1)*32, 32))
        emissive, peak = emissive_image(albedo, entry["glowshroomLight"])
        paint = deepcopy(document["materials"][base])
        # CMU14 - include incident plant light on saved grid decals.
        # CMU14 prior: paint["emissiveTexture"] = {"index": texture(emissive, "Terrain light "+slot)}
        add_emission(paint, emissive, peak, "Terrain light "+slot)
        document["materials"].append(paint)
        return len(document["materials"])-1

    def add_emission(paint, emissive, peak, name):
        paint["emissiveTexture"] = {"index": texture(emissive, name)}
        paint["emissiveFactor"] = [min(1.,peak)]*3
        if peak > 1:
            ext = "KHR_materials_emissive_strength"
            paint.setdefault("extensions",{})[ext] = {"emissiveStrength":peak}
            if ext not in document.setdefault("extensionsUsed",[]):
                document["extensionsUsed"].append(ext)
        # CMU14 - include incident plant light on saved grid decals.
        # CMU14 prior: document["materials"].append(paint)
        # CMU14 prior: return len(document["materials"])-1

    for key, (offset, count) in tile_offsets.items():
        entry=palette.get(key[0],{})
        sprite = entry.get('sprite')
        if entry.get("edgeComposition"):
            surfaces=edge_material(key[0])
        elif not sprite or (surfaces := material(sprite, key[1])) is None:
            continue
        if entry.get("glowshroomLight"):
            paint, mask = surfaces
            surfaces = glow_material(key[0], key[1], paint), mask
        for i in range(offset, offset+count):
            node, part = document['nodes'][i], parts[i]
            original = node['mesh']
            position_id = document['meshes'][original]['primitives'][0]['attributes']['POSITION']
            bounds = (*part['min'][:2], *part['max'][:2])
            uv = uv_for(position_id, bounds, math.radians(part.get('yaw', 0)), key[5])
            node['mesh'] = textured_mesh(original, *surfaces, uv, not sprite)
    # CMU14 - include incident plant light on saved grid decals.
    # CMU14 prior: def paint_decal(index,frame,name,tint=None):
    def paint_decal(index,frame,name,tint=None,incident=None):
        paint,mask=frame_material(frame,name,tint,sides=False)
        # CMU14 - include incident plant light on saved grid decals.
        if incident is not None:
            from planet_glow_lighting import emissive_field
            import numpy as np
            import zlib
            field = np.frombuffer(zlib.decompress(incident), dtype=np.float32).reshape(frame.height, frame.width, 3)
            emission, peak = emissive_field(frame, field)
            add_emission(document['materials'][paint], emission, peak, f"Decal light {index}")
        node=document['nodes'][index]
        primitive=document['meshes'][node['mesh']]['primitives'][0]
        uv=uv_for(primitive['attributes']['POSITION'],(0,0,1,1),0,0)
        node['mesh']=textured_mesh(node['mesh'],paint,mask,uv,True)

    for index, art, tint in decal_offsets or []:
        from urllib.parse import unquote
        path=resource_path(ROOT.parents[1],unquote(art["textureUrl"].removeprefix("/resources")))
        w,h=art["size"]
        with Image.open(path) as sheet:
            frame=sheet.crop((0,0,w,h)).convert("RGBA")
        paint_decal(index,frame,path.stem,tint)
    for index, image in stain_frames:
        paint_decal(index,image,"Saved wall stain composite")
    for index, batch in composites:
        from io import BytesIO
        with Image.open(BytesIO(batch['png'])) as frame:
            # CMU14 - include incident plant light on saved grid decals.
            # CMU14 prior: paint_decal(index,frame,f'Grid decals {index}')
            paint_decal(index,frame,f'Grid decals {index}',incident=batch.get('incident'))
    for index, part in enumerate(parts):
        if "stainUV" not in part and "treadUV" not in part:
            continue
        node = document["nodes"][index]
        primitive = document["meshes"][node["mesh"]]["primitives"][0]
        if "treadUV" in part:
            u,v,w,h,angle = part["treadUV"]
            bounds = (u-w/2,1-v-h/2,u+w/2,1-v+h/2)
        else:
            u0,v0,u1,v1 = part["stainUV"]
            bounds, angle = (u0,1-v1,u1,1-v0), 0
        uv = uv_for(primitive["attributes"]["POSITION"], bounds, angle, 0)
        node["mesh"] = textured_mesh(node["mesh"], primitive["material"], None, uv, True)
    document['buffers'][0]['byteLength'] = len(data)
    return bytes(data)


def default_export_center(scene):
    x, y, logical_level = scene['map']['defaultFocus']
    for level in scene['map'].get('levels', []):
        if level['z'] == logical_level:
            return [x, y, level.get('height', logical_level)]
    return [x, y, logical_level]


def export_region(scene, models, center, radius=20, inherited=False, floors=True, *, all_levels=False, whole_scene=False):
    if not math.isfinite(radius) or radius <= 0 or len(center) != 3 or not all(math.isfinite(v) for v in center):
        raise ValueError("Region requires a finite positive radius and three finite center coordinates")
    def inside(position):
        return (abs(position[0] - center[0]) <= radius and abs(position[1] - center[1]) <= radius
                and (all_levels or abs(position[2] - center[2]) < .01))

    library = {model["id"]: model for model in models}
    decal_sources = scene.get("sourceDecals",{})
    for model_id,art in decal_sources.items():
        w,h=art["size"]
        library[model_id]=dict(id=model_id,status="source decal",parts=[dict(
            min=[-w/64,-h/64,.005],max=[w/64,h/64,.006],color="#FFFFFF",label="grid decal")])
    geometry = {key: model['parts'] for key, model in library.items()} | scene.get('geometryVariants', {})
    stain_keys = {}
    def geometry_key(entity):
        if 'sharedCabinet' in entity and (level_of(entity),entity['sharedCabinet']) in exported_cabinets:
            return '$shared-ship-cabinet'
        if 'sharedUtilityGrille' in entity and (level_of(entity),entity['sharedUtilityGrille']) not in exported_modules:
            return entity['modelId']
        if (key := entity.get("sceneKey",entity["id"])) in stain_keys:
            return stain_keys[key]
        if entity['modelId'] in decal_sources:
            if 'decalCoordinates' in entity:
                return '$saved-decal-source'
            return entity['modelId'] + '/' + entity.get('decalTint','#FFFFFF')
        return entity.get('geometryKey', entity['modelId'])
    # CMU14 - preserve decals that cross the selected region boundary.
    from planet_grid_decals import decal_intersects
    crop = (center[0]-radius, center[1]-radius, center[0]+radius, center[1]+radius)

    def overlaps_decal(entity):
        if "decalCoordinates" not in entity:
            return False
        art = decal_sources.get(entity["modelId"])
        x, y, z = entity["position"]
        if not art or not (all_levels or abs(z-center[2]) < .01):
            return False
        angle = entity["yaw"]
        if art["snapCardinals"]:
            angle -= math.floor(entity["decalOwnerYaw"]/(math.pi/2)+.5)*(math.pi/2)
        return decal_intersects(x, y, art["size"], angle, crop)

    region = scene["instances"] if whole_scene else [
        # CMU14 prior: entity for entity in scene["instances"] if inside(entity["position"]) or
        entity for entity in scene["instances"] if inside(entity["position"]) or overlaps_decal(entity) or
        any(inside([x, y, entity["position"][2]]) for x, y in entity.get("loadoutSectionPositions", ()))]
    def source_state_proven(entity):
        model = library[entity['modelId']]
        # CMU14 - recheck the source identity before attaching a resin transition.
        if ('resinFrame' in entity or model['id'] == 'CMU3DHiveDoorXenoResin' and
                (entity.get('geometryKey') or entity.get('doorState') not in (None, 'Closed'))):
            from xeno_states import resin_source
            source = resin_source(entity, model)
            if not source or entity['geometryKey'] not in scene.get('geometryVariants', {}):
                return False
            geometry[entity['geometryKey']] = source['frames'][0]['parts']
            return True
        if model.get('foldingBarricadeLayers'):
            if entity.get('metalWire'):
                return (entity['prototype']=='CMBarricadeMetal' and entity.get('geometryKey') in scene.get('geometryVariants',{}) and
                        entity.get('foldingBarricadeState')==model['referenceState'])
            return (entity.get('prototype') == model['referencePrototype'] and
                    entity.get('foldingBarricadeState') == model['referenceState'] and entity.get('doorState') == model['doorState'])
        if model.get('grilleLayers'):
            return (entity.get('prototype') == model['referencePrototype'] and entity.get('grilleSourceLayers') and
                    entity.get('geometryKey') in scene.get('geometryVariants', {}))
        if model.get('airlockLayers'):
            return entity.get('airlockLayersResolved') and entity.get('geometryKey') in scene.get('geometryVariants', {})
        if model.get('emptyHullMount'):
            return entity.get('prototype')==model['referencePrototype'] and entity.get('hullMountPose')=='empty'
        if model.get('emptyUtilityMount'):
            from empty_utility_mount import exact_owner
            return (exact_owner(entity, model) and entity.get('utilityMountPose') == 'empty' and
                    not entity.get('geometryKey'))
        if model.get('foamAppearance') or model.get('solutionAppearance'):
            try:
                if model.get('foamAppearance'):
                    from foam_wall_states import compose_parts
                    pose = entity['foamPose']
                    expected = compose_parts(model, pose['edgeMask'], pose['spriteTint'])
                else:
                    from solution_glass_states import compose_parts
                    pose = entity['solutionPose']
                    expected = compose_parts(model, pose['layers'], pose['spriteTint'])
                actual = scene['geometryVariants'][entity['geometryKey']]
                return appearance_parts_key(actual) == appearance_parts_key(expected)
            except (ValueError, KeyError, TypeError):
                return False
        if model.get('chargerAppearance'):
            from charger_states import compose_parts
            pose = entity.get('chargerPose', {})
            try:
                compose_parts(model, pose['light'], pose['frame'], pose['inserted'])
            except (ValueError, KeyError, TypeError):
                return False
            return entity.get('geometryKey') in scene.get('geometryVariants', {})
        if model.get('reagentTankAppearance'):
            pose = entity.get('reagentTankPose', {})
            return (pose.get('state') in ('tn_color-1', 'tn_color-2') and type(pose.get('visible')) is bool and
                    entity.get('geometryKey') in scene.get('geometryVariants', {}))
        return (not model.get('spriteStates') or
                entity.get('spriteState') in model['spriteStates'] and entity.get('spriteFrame') == 0 and
                entity.get('geometryKey') in scene.get('geometryVariants', {}))
    def level_of(record):
        return record.get('level', scene['map'].get('level', 0))

    from planet_outdoor_appearance import SALVAGE_LITTER, salvage_litter_reference
    from lighter_states import preview_matches as lighter_preview

    def valid_preview(entity):
        if not isinstance(entity.get('sceneryPreviewSeed'), int):
            return False
        model = library[entity['modelId']]
        # CMU14 - only generated source decals can take this preview route.
        if entity.get("decalMarker"):
            from planet_decal_preview import MARKERS
            return (entity["decalMarker"] in MARKERS and isinstance(entity.get("decalMarkerUid"), int)
                    and isinstance(entity.get("decalAttempt"), int) and entity.get("savedDecalId") is None
                    and "decalCoordinates" in entity and entity["modelId"] in decal_sources
                    and entity["modelId"] == "decal:" + entity["prototype"])
        # CMU14 - only exact descendants of the two CM tree pools are eligible.
        if entity.get("treeMarker"):
            from planet_tree_preview import valid_tree_preview
            return valid_tree_preview(entity, model)
        # CMU14 - the smoke marker is not an ordinary wall binding.
        if entity.get("fogMarker"):
            from planet_fog_preview import matches
            return matches(entity, model)
        # CMU14 - require the exact spawner pool and bound child.
        if entity.get("potMarker"):
            from planet_pot_preview import matches
            return matches(entity, model)
        if lighter_preview(entity, model):
            return True
        owner = entity['prototype']
        bound = owner in model.get('randomSpritePrototypes', ()) or (
            owner in SALVAGE_LITTER and owner == salvage_litter_reference(model))
        return bound and entity.get('randomSpriteState') == model.get('referenceState')

    selected, omissions = [], Counter()
    appearance_details = {}
    for entity in region:
        kind = entity.get('matchKind')
        if not entity.get('modelId'):
            reason = 'unsupported saved appearance' if entity.get('unsupportedState') else 'no model binding'
        elif entity['modelId'] not in library:
            reason = 'model missing from library'
        elif kind == 'inherited' and not inherited:
            reason = 'inherited candidate'
        elif kind == 'scenery-preview' and not valid_preview(entity):
            reason = 'unsupported scenery preview'
        elif kind not in ('exact', 'inherited', 'scenery-preview') or not source_state_proven(entity):
            reason = 'unsupported saved appearance'
        else:
            selected.append(entity)
            continue
        key = level_of(entity), entity['prototype'], reason
        omissions[key] += 1
        if whole_scene and reason == 'unsupported saved appearance' and entity.get('unsupportedState'):
            appearance_details.setdefault(key, Counter())[entity['unsupportedState']] += 1
    def tile_inside(tile):
        yaw = tile.get("yaw", 0)
        return inside([tile["x"] + .5 * (math.cos(yaw) - math.sin(yaw)),
                       tile["y"] + .5 * (math.sin(yaw) + math.cos(yaw)), tile["z"]])

    tile_entries = scene.get("tiles", []) if floors else []
    if not whole_scene:
        tile_entries = [tile for tile in tile_entries if tile_inside(tile)]
    from planet_wall_stain_projection import portable_stain_layers
    stain_keys, stain_composites = portable_stain_layers(selected, library)
    geometry["$coincident-stain-layer"] = []
    for key in stain_composites:
        geometry[key] = [dict(min=[-1,-1.5,.011],max=[1,1.5,.012],color="#FFFFFF",label="Saved wall stains")]
    exported_modules = {(level_of(e),e['id']) for e in selected if e.get('utilityMountPose')=='empty'}
    exported_cabinets={(level_of(e),e['id']) for e in selected if e.get('cabinetOwners')}
    geometry['$shared-ship-cabinet']=[]
    occurrences = Counter(geometry_key(entity) for entity in selected)
    from planet_placed_liquids import PlacedCobwebs, PlacedLiquids, PlacedWaterWaves, PlacedShepWaves, PlacedRiverWaves, PlacedFog, placed_scenery_clips
    from planet_placed_liquids import PlacedCharonWalkways
    clips = [PlacedCharonWalkways(selected, library, geometry, occurrences, geometry_key),
             PlacedLiquids(selected, library, geometry, occurrences, geometry_key),
             PlacedWaterWaves(selected, library, geometry, occurrences, geometry_key),
             PlacedShepWaves(selected, library, geometry, occurrences, geometry_key),
             PlacedRiverWaves(selected, library, geometry, occurrences, geometry_key),
             PlacedFog(selected, library, geometry, occurrences, geometry_key)]
    # CMU14 - preserve the saved resin door motion.
    from planet_placed_liquids import PlacedResinDoor
    clips.append(PlacedResinDoor(selected, library, geometry, occurrences, geometry_key))
    clips.extend(placed_scenery_clips(selected, library, geometry, occurrences, geometry_key))
    clips.extend(PlacedCobwebs(proto, selected, library, geometry, occurrences, geometry_key)
                 for proto in ("Cobweb1", "Cobweb2"))
    from planet_portable_decals import bake_decals
    batches = bake_decals(selected, decal_sources, ROOT.parents[1])
    geometry['$saved-decal-source'] = []
    decal_poses = {geometry_key(e):(e['modelId'],e.get('decalTint','#FFFFFF')) for e in selected
                  if e['modelId'] in decal_sources and 'decalCoordinates' not in e}
    geometry.update({key:library[uid]['parts'] for key,(uid,_) in decal_poses.items()})
    used = sorted(occurrences)
    floor_part_count = sum(len(tile.get('floorFragments', [[0,0,1,1]])) + bool(tile.get('elevationRamp')) for tile in tile_entries)
    part_count = sum(count * len(geometry[key]) for key, count in occurrences.items()) + floor_part_count + len(batches)
    if part_count == 0:
        raise ValueError("No mapped geometry or floors inside this region")
    if part_count > MAX_PARTS and not whole_scene:
        raise ValueError(f"Region has {part_count:,} parts; reduce radius below the {MAX_PARTS:,}-part export budget")
    # One shared cube buffer and one mesh/material per color across all instances.
    templates, offsets, parts = {}, {}, []
    for model_id in used:
        offsets[model_id] = (len(parts), len(geometry[model_id]))
        # Layout variants can retain YAML's comma-separated bounds, while the
        # model library uses numeric vectors. Normalize this export boundary.
        parts.extend({**part, 'min': vector(part['min']), 'max': vector(part['max']),
                      'label': part.get('label', f'{model_id} part {i}')}
                     for i, part in enumerate(geometry[model_id], 1))
    palette = scene.get("tilePalette", {})
    def tile_key(tile):
        ramp = tile.get('elevationRamp')
        slope = (*ramp['direction'], ramp['top']-ramp['bottom']) if ramp else ()
        slot = str(tile["palette"])
        flags = tile.get('rotationMirroring', 0) & 7 if palette.get(slot, {}).get('allowRotationMirror') else 0
        return slot, int(tile.get("variant", 0)), tuple(tuple(r) for r in tile.get('floorFragments', [[0,0,1,1]])), tile.get('foundationDepth', .07), slope, flags

    tile_offsets = {}
    for key in sorted({tile_key(tile) for tile in tile_entries}):
        entry = palette.get(key[0], {})
        variants = entry.get("variantColors", [])
        color = variants[key[1]] if 0 <= key[1] < len(variants) else entry.get("color", "#69737B")
        tile_offsets[key] = (len(parts), len(key[2]) + bool(key[4]))
        for index, (x0,y0,x1,y1) in enumerate(key[2]):
            parts.append({"min": [x0, y0, -key[3]], "max": [x1, y1, -.01],
                          "label": f"floor-{key[:2]}-fragment{index}", "color": color})
        if key[4]:
            dx, dy, rise = key[4]
            parts.append({'min': [0, 0, -.01], 'max': [1, 1, rise-.01], 'shape': 'WedgeY',
                          'yaw': math.degrees(math.atan2(-dx, dy)), 'label': 'threshold ramp', 'color': color})
    composites = []
    for batch in batches:
        w,h=batch['size']
        composites.append((len(parts),batch))
        parts.append(dict(min=[-w/2,-h/2,.005],max=[w/2,h/2,.006],color='#FFFFFF',label='Grid decals'))
    name = scene["map"].get("name") or Path(scene["map"]["path"]).stem
    document, binary = glb_document({"id": "CMUMapScene", "label": f"{name} region", "status": "draft",
                                     "sourcePrototypes": [], "parts": parts})
    if tile_offsets or decal_poses or composites or stain_composites or any("stainUV" in part or "treadUV" in part for part in parts):
        decal_offsets=[(offsets[key][0],decal_sources[uid],tint) for key,(uid,tint) in decal_poses.items()]
        stain_frames = [(offsets[k][0],frame) for k,(frame,_) in stain_composites.items()]
        binary = texture_floor_tops(document, binary, palette, tile_offsets, parts, decal_offsets, composites, stain_frames)
    for index, _ in composites:
        templates['grid-decals/'+str(index)] = [document['nodes'][index]]
    for model_id, (start, count) in offsets.items():
        templates[model_id] = document["nodes"][start:start + count]
    tile_templates = {key: document["nodes"][offset:offset+count] for key, (offset,count) in tile_offsets.items()}
    from planet_foam_shell import attach as attach_foam_shells
    binary, foam_shells = attach_foam_shells(document, binary, templates, selected, geometry_key)
    from planet_glow_minerals import attach as attach_glow_minerals
    binary, glow_meshes = attach_glow_minerals(document, binary, templates, selected, geometry_key, clips)
    if whole_scene:
        from scene_meshes import bake_scene_meshes
        shared_meshes, binary = bake_scene_meshes(document, binary, templates | tile_templates)
        document['scenes'][0]['name'] = name
    document["nodes"] = []
    document["scenes"][0]["nodes"] = []
    document["asset"]["generator"] = "CMU saved-map exporter"
    document["asset"]["copyright"] = "CMU contributors; retain Garrison/SOURCES*.md and source RSI attributions."
    nodes = document["nodes"]
    level_info = {entry['z']: entry for entry in scene['map'].get('levels', [])}
    level_roots = {level: [] for level in level_info} if whole_scene else {}

    def attach_mesh(root, key, template):
        if whole_scene:
            if template:
                nodes[root]['mesh'] = shared_meshes[key]
        elif template:
            nodes[root]['children'] = list(range(root + 1, root + 1 + len(template)))
            nodes.extend(deepcopy(template))

    def add_root(index, record):
        if all_levels or whole_scene:
            level = level_of(record)
            level_roots.setdefault(level, []).append(index)
        else:
            document['scenes'][0]['nodes'].append(index)

    for index, batch in composites:
        root = len(nodes)
        x,y,z = batch['position']
        yaw = batch['yaw']
        key='grid-decals/'+str(index)
        nodes.append(dict(name='Grid decals',translation=[x,z,-y],rotation=[0,math.sin(yaw/2),0,math.cos(yaw/2)],
                          extras=dict(decalSources=batch['ids'])))
        attach_mesh(root,key,templates[key])
        add_root(root,{} if batch['level'] is None else batch)
    for entity in selected:
        model = library[entity["modelId"]]
        root = len(nodes)
        x, y, z = entity["position"]
        offset = entity.get("renderOffset", [0, 0, 0])
        x, y, z = x + offset[0], y + offset[1], z + offset[2]
        if 'sourceOffset' in entity:
            x += entity['sourceOffset'][0]
            y += entity['sourceOffset'][1]
        yaw = entity.get('renderYaw', entity["yaw"])
        if entity.get('outdoorPresentation') in ('source atmosphere', 'saved garden flamingo'):
            # The scene has already selected the RSI frame for a view from
            # map south. Keep the upright face square to that camera.
            yaw = 0.0
        if entity.get('decalGridYaw') is not None:
            yaw -= math.floor(entity['decalGridYaw']/(math.pi/2)+.5)*math.pi/2
        mesh_key = glow_meshes.get(id(entity)) or foam_shells.get(id(entity), geometry_key(entity))
        template = templates[mesh_key]
        nodes.append({"name": f"{entity['prototype']} #{entity['id']}",
                      "translation": [x, z, -y], "rotation": [0, math.sin(yaw / 2), 0, math.cos(yaw / 2)],
                      "extras": {"savedUid": entity["id"], "sourcePrototype": entity["prototype"],
                                 "modelId": model["id"], "matchKind": entity["matchKind"], "status": model["status"],
                                 "sourcePosition": entity['position'], "sourceYaw": entity['yaw'], "renderYaw": yaw,
                                 "connectionMask": entity.get('connectionMask'),
                                 "layoutAlignment": entity.get('layoutAlignment'),
                                  "doorState": entity.get('doorState'),
                                  "folded": entity.get('folded'),
                                 "referenceState": entity.get('referenceState'),
                                 "randomSpriteState": entity.get('randomSpriteState'),
                                 "stateOverrideComponents": entity.get("stateOverrideComponents", [])}})
        if not any(clip.attach(nodes, root, mesh_key, templates, attach_mesh) for clip in clips):
            attach_mesh(root, mesh_key, template)
        # CMU14 - a saved door timer does not contain the exact displayed frame.
        if 'resinFrame' in entity:
            nodes[root]['extras']['resinDoorPreview'] = dict(initialFrame=0, state=entity['referenceState'])
        if mesh_key=='$shared-ship-cabinet':
            nodes[root]['extras']['sharedCabinet']=entity['sharedCabinet']
        # CMU14 - snapshot metadata stays separate from looping smoke animation.
        if "fogLifetimeSeconds" in entity or "fogPreviewPreset" in entity:
            for key in ("fogLifetimeSeconds", "fogPreviewPreset", "fogPreviewSeconds"):
                if key in entity:
                    nodes[root]["extras"][key] = entity[key]
        if entity.get('cabinetOwners'):
            nodes[root]['extras']['cabinetOwners']=entity['cabinetOwners']
        if entity['matchKind'] == 'scenery-preview':
            nodes[root]['extras']['sceneryPreviewSeed'] = entity['sceneryPreviewSeed']
            # CMU14 - distinguish spawned fog from directly placed walls.
            if entity.get("fogMarker"):
                nodes[root]["extras"]["fogMarker"] = entity["fogMarker"]
            # CMU14 - the marker is saved, the chosen decal and index are generated.
            # CMU14 - record the tree spawner and position sample alongside the seed.
            if entity.get("treeMarker"):
                nodes[root]["extras"].update(treeMarker=entity["treeMarker"], treeOffset=entity["treeOffset"])
            # CMU14 - depth in engine Y maps to portable Z.
            if entity.get("potMarker"):
                from planet_pot_preview import FIELDS
                nodes[root]["extras"].update({k: entity[k] for k in FIELDS})
                nodes[root]["extras"]["savedUid"] = entity["potMarkerUid"]
                if "potDepthScale" in entity:
                    nodes[root]["scale"] = [1, 1, entity["potDepthScale"]]
            if entity.get("decalMarker"):
                extras = nodes[root]["extras"]
                extras.update({k:entity[k] for k in ("decalMarker", "decalMarkerUid", "decalAttempt")})
                extras["savedUid"] = entity["decalMarkerUid"]
        if geometry_key(entity) in stain_composites:
            nodes[root]["extras"]["stainSources"] = stain_composites[geometry_key(entity)][1]
        if 'decalIndex' in entity:
            nodes[root]['extras'].update({k:entity[k] for k in ('decalIndex','savedDecalId','decalZIndex','decalGrid')})
            nodes[root]['extras']['sceneKey'] = entity.get('sceneKey',entity['id'])
        if model.get('airlockLayers'):
            nodes[root]['extras']['airlockSnapshot'] = {'state': entity['referenceState'], 'frame': 0}
        if model.get('grilleLayers'):
            nodes[root]['extras']['grilleSourceLayers'] = entity['grilleSourceLayers']
        if model.get('foldingBarricadeLayers'):
            nodes[root]['extras']['metalBarricadeSnapshot'] = {
                'body':entity['foldingBarricadeState'], 'wired':entity.get('metalWire', False)}
        if model.get('emptyHullMount'):
            nodes[root]['extras']['hullMountPose']=entity['hullMountPose']
        if model.get('emptyUtilityMount'):
            nodes[root]['extras']['utilityMountPose'] = entity['utilityMountPose']
        if 'sharedUtilityGrille' in entity and (level_of(entity),entity['sharedUtilityGrille']) in exported_modules:
            nodes[root]['extras']['sharedUtilityGrille'] = entity['sharedUtilityGrille']
        if model.get('poweredLightStates'):
            nodes[root]['extras']['poweredLightPreview'] = {
                'state': entity.get('poweredLightState', model['referenceState']), 'runtimeStateKnown': False}
        if model.get('barricadeDamageStates'):
            nodes[root]['extras']['barricadeDamageState'] = entity.get('barricadeDamageState', '0')
            if 'barricadeWired' in entity:
                nodes[root]['extras']['barricadeWired'] = entity['barricadeWired']
            if 'barricadeAcidFrame' in entity:
                nodes[root]['extras']['barricadeAcidFrame'] = entity['barricadeAcidFrame']
            nodes[root]['extras']['runtimeStateKnown'] = False
        if model.get('doorButtonStates'):
            nodes[root]['extras']['spriteFramePreview'] = {
                'state': model['referenceState'], 'frame': 0,
                'power': 'default powered source pose', 'runtimeStateKnown': False}
        if model.get('chargerAppearance'):
            nodes[root]['extras']['chargerPreview'] = {**entity['chargerPose'], 'runtimeStateKnown': False}
        for field in ('foam', 'solution'):
            if model.get(field+'Appearance'):
                nodes[root]['extras'][field+'Preview'] = {**entity[field+'Pose'], 'runtimeStateKnown': False}
        if model.get('spriteStates'):
            if 'folderPreview' in entity:
                nodes[root]['extras']['folderPreview'] = entity['folderPreview']
            nodes[root]['extras']['spriteStatePreview'] = {
                'state': entity['spriteState'], 'frame': entity['spriteFrame'],
                'sourceSpriteOffset': model['sourceSpriteOffset'], 'runtimeStateKnown': False}
        add_root(root, entity)
    for tile in tile_entries:
        root = len(nodes)
        yaw = tile.get("yaw", 0)
        template = tile_templates[tile_key(tile)]
        nodes.append({"name": f"Tile {tile['palette']} at {tile['x']}, {tile['y']}",
                      "translation": [tile["x"], tile["z"] + tile.get('elevation', 0), -tile["y"]],
                      "rotation": [0, math.sin(yaw / 2), 0, math.cos(yaw / 2)]})
        if tile.get('openingSources'):
            nodes[root]['extras'] = {'openingSources':tile['openingSources'],
                                    'floorFragments':tile.get('floorFragments', [[0,0,1,1]])}
        attach_mesh(root, tile_key(tile), template)
        add_root(root, tile)
    for level, children in sorted(level_roots.items()):
        info = level_info.get(level, {})
        extras = {'level': level, 'physicalHeight': info.get('height', level)}
        if path := info.get('path'):
            extras['sourceMap'] = path
        if 'roundStartStorage' in info:
            extras['roundStartStorage'] = info['roundStartStorage']
        group = len(nodes)
        nodes.append({'name': info.get('label', f'Level {level:+d}'), 'extras': extras})
        if children:
            nodes[group]['children'] = children
        document['scenes'][0]['nodes'].append(group)
    report = {"schemaVersion": 1, "map": scene["map"]["path"], "center": list(center), "radius": radius,
              "exportedEntities": len(selected), "omittedEntities": len(region) - len(selected),
              "floorTiles": len(tile_entries), "floorParts": floor_part_count, "solidParts": part_count,
              "triangles": sum(count * triangle_count(geometry[key]) for key, count in occurrences.items()) + floor_part_count * 12 + 2 * len(batches)
                           - 4 * sum(bool(tile.get('elevationRamp')) for tile in tile_entries),
              "models": used, "includeInheritedCandidates": inherited,
              "limitations": ["Offline art review, not a playable map or visibility feed.",
                              "Draft geometry; connected panel axes follow source neighbour keys. Detailed states, lighting, decals and layered sprites remain incomplete.",
                              "Unmapped entities are omitted. Tile sides and missing tile artwork use approximate colors."]}
    storage = {info['path']: info['roundStartStorage'] for info in level_info.values() if 'roundStartStorage' in info}
    if storage:
        document['scenes'][0].setdefault('extras', {})['roundStartStorage'] = storage
        report['roundStartStorage'] = storage
    scenery_counts = Counter(e['prototype'] for e in selected if e['matchKind'] == 'scenery-preview')
    if scenery_counts:
        report['seededSceneryPlacements'] = dict(sorted(scenery_counts.items()))
    if whole_scene:
        report.pop('center')
        report.pop('radius')
        report['scope'] = 'entire input scene'
        report['sharedMeshes'] = len(document['meshes'])
        report['omissions'] = []
        for key, count in omissions.most_common():
            level, prototype, reason = key
            row = {'level': level, 'prototype': prototype, 'reason': reason, 'placements': count}
            if key in appearance_details:
                row['details'] = dict(appearance_details[key].most_common())
            report['omissions'].append(row)
    if all_levels or whole_scene:
        report['exportedLevels'] = sorted(level_roots)
    animated = [e for e in selected if library[e['modelId']].get('doorButtonStates')]
    tanks = [e for e in selected if library[e['modelId']].get('reagentTankAppearance')]
    if tanks:
        report['reagentTankLayerSnapshots'] = len(tanks)
        report['limitations'].append('Reagent tanks use serialized/default sprite layer snapshots, not live solution-derived Fill colors or states.')
    if animated:
        report['sourceFramePreviewInstances'] = len(animated)
        report['limitations'].append('Door controls use their default powered source pose. This saved-map region has no live power state or replayed animation clips.')
    sprite_states = [e for e in selected if library[e['modelId']].get('spriteStates') and not any(geometry_key(e) in clip.poses for clip in clips)]
    if sprite_states:
        report['spriteStatePreviewInstances'] = len(sprite_states)
        report['limitations'].append('Generic RSI states use the first frame of the proven saved/default source appearance. Unknown appearances are omitted; scene exports do not replay library animation clips.')
    for clip in clips:
        binary = clip.encode(document, binary)
    document["extras"] = report
    return encode_glb(document, binary), report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, default=ROOT / "generated/redux-scene.json")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--center", type=float, nargs=3, metavar=("X", "Y", "Z"))
    parser.add_argument("--radius", type=float)
    parser.add_argument("--include-inherited", action="store_true")
    parser.add_argument("--no-floors", action="store_true")
    parser.add_argument("--all-levels", action="store_true", help="Export the selected XY region on every level in a stacked scene")
    parser.add_argument("--whole-scene", action="store_true", help="Export all positions and decks in the input scene using shared meshes")
    args = parser.parse_args()
    if args.whole_scene and (args.center is not None or args.radius is not None):
        parser.error("--whole-scene uses every position in the input scene and cannot be combined with --center or --radius")
    if args.output is None:
        args.output = ROOT / 'generated' / ('whole-scene.glb' if args.whole_scene else 'garrison-region.glb')
    from scene_io import read_scene
    scene = read_scene(args.scene)
    placed_ids = {entity["modelId"] for entity in scene["instances"] if entity.get("modelId")}
    data, report = export_region(scene, load_models(WORLD_SOURCE, scene_model_ids=placed_ids), args.center or default_export_center(scene),
                                 20 if args.radius is None else args.radius, args.include_inherited, not args.no_floors,
                                 all_levels=args.all_levels, whole_scene=args.whole_scene)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    args.output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Exported {report['exportedEntities']} entities and {report['floorTiles']} floors to {args.output}")
    print(f"Omitted {report['omittedEntities']} placements. Model status follows the authored library.")


if __name__ == "__main__":
    main()
