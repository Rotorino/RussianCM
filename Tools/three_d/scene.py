#!/usr/bin/env python3
"""Export a saved gameMap level for local 3D review, without running the game.

The format-7 entity stream is read a component at a time. Saved grid decals, tile
chunks, transforms, containment and appearance overrides supply the scene.
Tile decoding follows Robust's MapChunkSerializer.
This is an offline saved-map inspection tool, not a live gameplay renderer.
"""

from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
from functools import cache
import hashlib
import json
import math
from pathlib import Path
import re
import struct
from typing import Any
from urllib.parse import quote

from PIL import Image, ImageColor

import inventory as art_inventory
from placement import resolve_placements
from layout import resolve_layout, source_cardinal_turn
from fire_cabinet_states import is_cabinet, select as select_cabinet
from area_power_states import IDS as AREA_POWER_MODELS, resolve as resolve_area_power
from wooden_cabinet_states import MODELS as STORAGE_CASE_MODELS, resolve_scene_pose as resolve_storage_case
from campfire_states import MODELS as CAMPFIRE_MODELS, resolve as resolve_campfire
from air_scrubber_states import REFS as SCRUBBERS, resolve as resolve_scrubber
from field_optics_states import MODELS as FIELD_OPTICS, PROTOTYPES as OPTICS_PROTOTYPES, planet_camouflages, resolve as resolve_optics

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STORAGE_CAPTURE = Path(__file__).parent / "generated/all-maps/round-start-storage.json"
MAP_DEFINITIONS = {
    "classic": ("Legacy/stable_garrison.yml", "stablegarrison"),
    "redux": ("StableGarrison/stable_garrison_redux.yml", "StableGarrisonRedux"),
}
STATE_COMPONENTS = {"Appearance", "Door", "Foldable", "RandomSprite", "Storage", "EntityStorage", "ItemCabinet",
                    "WallMount", "Rotatable", "LightToggle", "ItemToggle", "PowerCellSlot", "Charger",
                    "Stack", "StackLayerThreshold", "ItemCounter", "GenericVisualizer", "WebbingClothing", "CMUItemStain"}
READ_COMPONENTS = {"Dice", "Transform", "Map", "MapGrid", "DecalGrid", "DecalChunk", "ChunkEntity", "ContainerContainer", "GasCanister", "Sprite", "IconSmooth", *STATE_COMPONENTS,
                   "Damageable", "Injurable", "DamageVisuals", "Barbed", "SprayAcided", "Corrodible", "Flammable", "RotationDrawDepth",
                   "HandheldLight", "ToggleableVisuals", "SubFloorHide", "PowerChargerVisuals", "ItemMapper", "Campfire",
                   "ItemSlots", "Openable", "ContainerFill", "Battery", "ApcPowerReceiver", "RMCPowerReceiver", "RMCApc", "WiresPanel", "SpriteSetRenderOrder", "NodeContainer", "CableLayer", "CableVis", "CableVisualizer",
                   "Tag", "SmoothEdge", "CMIconSmooth", "Weldable", "PaperLabel", "EntityStorageVisuals", "Solution", "SolutionContainerVisuals",
                   "SolutionContainerManager", "CMU3DElevation", "CMUZLevelHighGround", "Lock", "LockVisuals",
                   "SurveillanceCameraVisuals","PoweredLight","PoweredLightVisuals","UniversalRecorder","UniversalRecorderTape",
                   "UniversalRecorderRuntime","UniversalRecorderTapeRuntime","AtmosPipeLayers","AtmosPipeColor","PipeAppearance",
                   "GasPressurePump","GasVolumePump","GasValve","GasPassiveGate"}


def finite_vector(value: Any, length: int = 2) -> tuple[float, ...]:
    values = value.split(",") if isinstance(value, str) else value
    if not isinstance(values, (list, tuple)) or len(values) != length:
        raise ValueError(f"Expected {length} coordinates: {value!r}")
    result = tuple(float(coordinate) for coordinate in values)
    if not all(math.isfinite(coordinate) for coordinate in result):
        raise ValueError("Coordinates must be finite")
    return result


def radians(value: Any) -> float:
    """Robust angles are degrees unless the serialized scalar ends with 'rad'."""
    text = str(value).strip()
    angle = float(text[:-3]) if text.endswith("rad") else math.radians(float(text))
    if not math.isfinite(angle):
        raise ValueError("Rotation must be finite")
    return angle


def select_map(definition: dict, level: int) -> str:
    if level == 0:
        return definition["mapPath"]
    paths = definition.get("mapsAbove" if level > 0 else "mapsBelow", [])
    if abs(level) > len(paths):
        raise ValueError(f"Configured map has no level {level}")
    return paths[abs(level) - 1]


def configured_map(root: Path, variant: str, level: int) -> tuple[Path, dict]:
    filename, prototype_id = MAP_DEFINITIONS[variant]
    path = root / "Content.CMU/Resources/Prototypes/CMU14/Maps/Planets" / filename
    definitions = art_inventory.load_yaml(path.read_text(encoding="utf-8-sig"))
    definition = next(entry for entry in definitions if entry.get("type") == "gameMap" and entry.get("id") == prototype_id)
    return configured_level(root, definition, level), definition


def configured_level(root: Path, definition: dict, level: int) -> Path:
    reference = select_map(definition, level)
    result = art_inventory.resource_path(root, reference)
    if result is None:
        raise FileNotFoundError(reference)
    return result


def read_map(path: Path, migrations: dict | None = None) -> tuple[dict, dict[int, dict]]:
    """Parse format-7 headers and selected components, never the complete map AST."""
    records: dict[int, dict] = {}
    header_lines: list[str] = []
    component_lines: list[str] = []
    in_entities = False
    current_prototype = ""
    current: dict | None = None
    current_component: str | None = None

    def finish_component() -> None:
        nonlocal component_lines
        if component_lines and current is not None and current_component is not None:
            body = "".join(component_lines)
            current["components"][current_component] = art_inventory.load_yaml(body)
        component_lines = []

    def finish_entity() -> None:
        finish_component()
        if current is None:
            return
        uid = current["id"]
        if uid <= 0 or uid in records:
            raise ValueError(f"Nonpositive or duplicate saved entity UID {uid} in {path}")
        records[uid] = current

    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if not in_entities:
                if line.rstrip() == "entities:":
                    in_entities = True
                else:
                    header_lines.append(line)
                continue
            if line.startswith("- proto:"):
                finish_entity()
                current = None
                current_component = None
                current_prototype = str(art_inventory.load_yaml(line.split(":", 1)[1]) or "")
            elif line.startswith("  - uid:"):
                finish_entity()
                current = {"id": int(line.split(":", 1)[1]), "prototype": current_prototype,
                           "components": {}, "componentTypes": []}
                current_component = None
            elif line.startswith("    - type:"):
                finish_component()
                if current is None:
                    raise ValueError(f"Component without an entity in {path}")
                current_component = str(art_inventory.load_yaml(line.split(":", 1)[1]))
                current["componentTypes"].append(current_component)
                # CMU14 - compare saved contents with the two-step load indicator.
                if (current_component in READ_COMPONENTS or current_component == 'Occluder' or
                        # CMU14 - read the occupied cylinder in the Solaris map.
                        (current_prototype == 'RMCWeaponRevolverM44Empty' and
                         current_component == 'RevolverAmmoProvider') or
                        # CMU14 - compare the saved point light with its handheld switch.
                        (current_prototype == 'CMUFlashlightLanternTactical' and current_component == 'PointLight') or
                        (current_component == 'BallisticAmmoProvider' and
                         current_prototype in ('AU14MagazineRifleM20A', 'CMMagazinePistolMK80')) or
                        # CMU14 - preserve saved terrain and lamp data.
                        # CMU14 prior: (current_prototype == 'RMCGlowshroom' or current_prototype.startswith('CMUCharonsCrucibleFloraAlien')) and current_component == 'PointLight' or current_prototype == 'RMCUtilityAttachmentPoint' or
                        # CMU14 prior: (current_prototype in ('RMCGlowshroom', 'CMPottedPlant20') or current_prototype.startswith('CMUCharonsCrucibleFloraAlien')) and current_component == 'PointLight' or current_prototype == 'RMCUtilityAttachmentPoint' or
                        (current_prototype in ('RMCGlowshroom', 'CMPottedPlant20', 'RMCAlienBush1', 'PottedPlantBioluminscent') or current_prototype.startswith('CMUCharonsCrucibleFloraAlien')) and current_component == 'PointLight' or current_prototype == 'RMCUtilityAttachmentPoint' or
                        # Preserve paired artwork overrides for the observed single-sheet pose.
                        current_prototype == 'SheetUranium1' and current_component == 'Icon' or
                        current_component == 'Buckle' or
                        current_prototype == 'CMPortableSurgicalBed' and current_component == 'Strap' or
                        current_prototype in ('RMCRotaryPhone','RMCRotaryPhoneAdmin') and
                        current_component in ('RotaryPhone','RotaryPhoneReceiving') or
                        current_prototype in OPTICS_PROTOTYPES and current_component == 'ItemCamouflage' or
                        current_prototype.startswith('CMPaperBin') and current_component == 'Bin' or
                        current_prototype == 'ComputerFrame' and current_component == 'Construction' or
                        # CMU14 - preserve saved mineral colors.
                        # CMU14 prior: current_component == 'SpriteColor' and (migrations or {}).get(current_prototype,current_prototype) == 'RMCPaperCup' or
                        current_component == 'SpriteColor' and ((migrations or {}).get(current_prototype,current_prototype) == 'RMCPaperCup'
                            or current_prototype.startswith('RMCRockColourable')) or
                        current_prototype in SCRUBBERS and current_component in ('AtmosPipeColor','AtmosPipeLayers','GasVentScrubber','GasVentPump','GasOutletInjector','GasFilter','GasMixer')):
                    component_lines = [line[6:]]
            elif line.startswith("    mapInit:") and current is not None:
                finish_component()
                current_component = None
                current['postMapInit'] = line.partition(':')[2].strip().lower() == 'true'
            elif line.startswith("    missingComponents:"):
                finish_component()
                current_component = "missingComponents"
                if current is not None:
                    names = art_inventory.load_yaml(line.partition(':')[2]) or []
                    current['missingComponents'] = names if isinstance(names, list) else ['?']
            elif current_component == "missingComponents" and line.startswith("    - ") and current is not None:
                current['missingComponents'].append(line[6:].strip())
            elif line.startswith("      ") and component_lines:
                component_lines.append(line[6:])
            elif line.strip() and not line.startswith(("#", "    components:")):
                # Entity-level fields and document terminators end component data.
                finish_component()
                current_component = None
    finish_entity()
    header = art_inventory.load_yaml("".join(header_lines))
    if not in_entities or header.get("meta", {}).get("format") != 7:
        raise ValueError(f"Only format-7 maps are supported: {path}")
    if migrations:
        children = defaultdict(list)
        removed = []
        for uid, record in records.items():
            parent = record["components"].get("Transform", {}).get("parent")
            if isinstance(parent, int):
                children[parent].append(uid)
            saved = record["prototype"]
            if saved in migrations:
                record["savedPrototype"] = saved
                target = migrations[saved]
                if target is None:
                    removed.append(uid)
                else:
                    record["prototype"] = target
        while removed:
            uid = removed.pop()
            if records.pop(uid, None) is not None:
                removed.extend(children[uid])
    return header, records


class TransformError(ValueError):
    pass


class WorldTransforms:
    def __init__(self, records: dict[int, dict], defaults: dict[str, dict] | None = None):
        self.records = records
        self.defaults = defaults or {}
        self.cache: dict[int, tuple[float, float, float, int]] = {}

    def local(self, uid: int) -> dict:
        record = self.records[uid]
        default = self.defaults.get(record["prototype"], {}).get("Transform", {})
        return {**default, **record["components"].get("Transform", {})}

    def anchored_unit_grid_yaw(self, uid: int) -> float | None:
        local = self.local(uid)
        if local.get("anchored") is not True or not str(local.get("parent")).isdecimal():
            return None
        parent = int(local["parent"])
        grid = self.records.get(parent)
        if not grid or "MapGrid" in grid.get("missingComponents", ()):
            return None
        prototype = self.defaults.get(grid["prototype"], {}).get("MapGrid")
        saved = grid["components"].get("MapGrid")
        if prototype is None and saved is None:
            return None
        tile_size = {**(prototype or {}), **(saved or {})}.get("tileSize", 1)
        return self.resolve(parent)[2] if tile_size == 1 else None

    def resolve(self, uid: int, stack: tuple[int, ...] = ()) -> tuple[float, float, float, int]:
        if uid in self.cache:
            return self.cache[uid]
        if uid in stack:
            raise TransformError("Transform cycle: " + " -> ".join(map(str, (*stack, uid))))
        if uid not in self.records:
            raise TransformError("Missing transform parent: " + " -> ".join(map(str, (*stack, uid))))
        local = self.local(uid)
        try:
            x, y = finite_vector(local.get("pos", "0,0"))
            yaw = radians(local.get("rot", 0))
            parent_value = local.get("parent", 0)
            parent = 0 if parent_value in {None, "invalid", "null", ""} else int(parent_value)
        except (TypeError, ValueError) as error:
            raise TransformError(f"Invalid transform on {uid}: {error}") from error
        if parent:
            px, py, pyaw, root = self.resolve(parent, (*stack, uid))
            cosine, sine = math.cos(pyaw), math.sin(pyaw)
            result = px + cosine * x - sine * y, py + sine * x + cosine * y, pyaw + yaw, root
        else:
            result = x, y, yaw, uid
        self.cache[uid] = result
        return result


def decode_chunk(chunk: dict) -> list[dict]:
    """Decode tile index, flags, variant and mirroring in the engine's Y-major order."""
    version = int(chunk.get("version", 1))
    size = int(chunk.get("size", 16))
    if not 1 <= version <= 7 or not 1 <= size <= 256:
        raise ValueError(f"Unsupported tile chunk version/size: {version}/{size}")
    cx, cy = finite_vector(chunk["ind"])
    if not cx.is_integer() or not cy.is_integer():
        raise ValueError("Chunk indices must be integers")
    tile_struct = struct.Struct("<iBBB" if version >= 7 else "<iBB" if version >= 6 else "<HBB")
    data = base64.b64decode(chunk["tiles"], validate=True)
    if len(data) != tile_struct.size * size * size:
        raise ValueError(f"Tile chunk length {len(data)} does not match {size}x{size} version {version}")
    tiles = []
    for index, values in enumerate(tile_struct.iter_unpack(data)):
        tiles.append({"x": int(cx) * size + index % size, "y": int(cy) * size + index // size,
                      "palette": values[0], "flags": values[1], "variant": values[2],
                      "rotationMirroring": values[3] if version >= 7 else 0})
    return tiles


def hidden_container_entities(records: dict[int, dict]) -> set[int]:
    hidden = set()
    for record in records.values():
        containers = record["components"].get("ContainerContainer", {}).get("containers", {}) or {}
        for container in containers.values():
            if not isinstance(container, dict) or container.get("showEnts", False):
                continue
            children = [container.get("ent"), *(container.get("ents", []) or [])]
            hidden.update(child for child in children if isinstance(child, int) and child > 0)
    # Any child of a hidden entity is also hidden, including nested containers.
    children_by_parent: dict[int, list[int]] = defaultdict(list)
    for uid, record in records.items():
        parent = record["components"].get("Transform", {}).get("parent")
        if isinstance(parent, int):
            children_by_parent[parent].append(uid)
    queue = list(hidden)
    while queue:
        for child in children_by_parent.get(queue.pop(), []):
            if child not in hidden:
                hidden.add(child)
                queue.append(child)
    return hidden


def model_index(models: list[dict]) -> dict[str, list[dict]]:
    from planet_outdoor_appearance import salvage_fixed_reference
    result: dict[str, list[dict]] = defaultdict(list)
    for model in sorted(models, key=lambda item: (item.get("status") != "reviewed", item["id"])):
        for source in model.get("sourcePrototypes", []):
            result[source].append(model)
        if alias:=salvage_fixed_reference(model):
            result[alias].append(model)
    return result


def resolve_direction(instance, library):
    model = library.get(instance.get('modelId'))
    if not model or not model.get('directionalModels'):
        return True
    directions = model.get('sourceDirections')
    yaw = instance['yaw']
    target = None
    if directions in (4, 8) and math.isfinite(yaw) and len(model['directionalModels']) == directions:
        turn = math.floor(yaw / (math.tau / directions) + .5) % directions
        shore = directions == 4 and model.get('referenceRsi') in (
            '_RMC14/Tiles/planet/desert_water.rsi', '_RMC14/Tiles/sheperd/shep_beach.rsi')
        if shore or model.get('referencePrototype') in ('Rails','CMVentPump','GasPassiveVent','GasVentPump','CMUOutletInjector','GasFilter','GasMixer','CMUGasMixerFlipped') or model['id'].startswith(('CMU3DMapGasPipe','CMU3DMapBinary','CMU3DMapKevlonRoll')):
            turn = source_cardinal_turn(yaw)
        index = ((0, 2, 1, 3) if directions == 4 else (0, 4, 2, 6, 1, 7, 3, 5))[turn]
        target = library.get(model['directionalModels'][index])
        if (target and target.get('referenceDirection') == index and
                all(target.get(key) == model.get(key) for key in
                    ('directionalModels', 'sourceDirections', 'referenceRsi', 'referenceState', 'sourceSpriteRotates'))):
            instance.update(modelId=target['id'], modelStatus=target.get('status', 'draft'),
                            candidateModelIds=[target['id']], sourceDirection=index)
            return True
    instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                    candidateModelIds=[uid for uid in model['directionalModels'] if uid],
                    unsupportedState='No authored model for the selected source direction')
    return False


def match_model(prototype: dict, by_reference: dict[str, list[dict]]) -> dict:
    for reference in [prototype["id"], *prototype.get("ancestors", [])]:
        matches = by_reference.get(reference, [])
        if matches:
            return {"modelId": matches[0]["id"], "matchKind": "exact" if reference == prototype["id"] else "inherited",
                    "matchedPrototype": reference, "modelStatus": matches[0].get("status", "draft"),
                    "candidateModelIds": [model["id"] for model in matches]}
    return {"modelId": None, "matchKind": "unmapped", "matchedPrototype": None, "modelStatus": None}


def resolve_door_pose(instance: dict, door: dict, library: dict) -> bool:
    """Match explicit stable geometry to effective saved state. Never close an open passage by guessing."""
    state = door.get('state', 'Closed')
    instance['doorState'] = state
    reference_fields = {'Closed': ('closedSpriteState', 'closed'), 'Open': ('openSpriteState', 'open'),
                        'Opening': ('openingSpriteState', 'opening'), 'Closing': ('closingSpriteState', 'closing')}
    if state in reference_fields:
        field, fallback = reference_fields[state]
        instance['referenceState'] = door.get(field, fallback)
    model = library.get(instance.get('modelId'))
    if model is None:
        if state != 'Closed':
            instance['unsupportedState'] = f'Door {state}'
        return False
    # CMU14 - the windoor keeps one contact ID as the live airlock changes frames.
    if (model['id'] == 'CMU3DWindoor' and state == 'Open' and instance['referenceState'] == 'open' and
            model.get('perLayerAirlockFacing') and 'open' in model.get('airlockLayers', {})):
        return True
    if model.get('airlockLayers') and state in ('Opening','Closing') and instance['referenceState'] in model['airlockLayers']:
        # DoorSystem starts a Base flick on appearance. Its live client clock is not serialized.
        instance['airlockFrame'] = 0
        return True
    if state in ('Open', 'Closed'):
        if model.get('doorState', 'Closed') != state:
            model = library.get(model.get('alternateDoorModel'))
        if model is not None and model.get('doorState', 'Closed') == state:
            instance['modelId'] = model['id']
            instance['modelStatus'] = model.get('status', 'draft')
            instance['candidateModelIds'] = [model['id']]
            return True
    instance['baseModelId'] = instance['modelId']
    instance['modelId'] = None
    instance['matchKind'] = 'unmapped'
    instance['unsupportedState'] = f'Door {state}'
    return False


@cache
def robust_named_colors() -> dict[str, str]:
    """Read the engine's named RGBA constants, including its non-CSS colors."""
    path = ROOT / "RobustToolbox/Robust.Shared.Maths/Color.cs"
    text = path.read_text(encoding="utf-8")
    constants = {}
    for name, values in re.findall(r"public static Color (\w+) => new\(([\d, ]+)\);", text):
        channels = [int(value) for value in values.split(",")]
        if len(channels) == 4 and all(0 <= value <= 255 for value in channels):
            constants[name] = "#" + "".join(f"{value:02X}" for value in channels)
    table = re.search(r"\bDefaultColors\s*=.*?\{(.*?)\}\.ToFrozenDictionary\(\)", text, re.DOTALL)
    entries = re.findall(r'\["([^"\n]+)"\]\s*=\s*(\w+)', table[1]) if table else []
    if not entries or any(constant not in constants for _, constant in entries):
        raise ValueError(f"Cannot resolve the complete engine named-color table in {path}")
    return {name: constants[constant] for name, constant in entries}


def normalize_tint(value: str) -> str:
    """Return viewer-compatible hex while preserving Robust ColorSerializer semantics."""
    if not isinstance(value, str):
        raise ValueError(f"Invalid Robust color: {value!r}")
    if re.fullmatch(r"#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{4}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})", value):
        digits = value[1:].upper()
        if len(digits) in (3, 4):
            digits = "".join(character * 2 for character in digits)
        normalized = "#" + digits
    else:
        normalized = robust_named_colors().get(value.lower())
        if normalized is None:
            raise ValueError(f"Unknown Robust color: {value!r}")
    return normalized[:-2] if len(normalized) == 9 and normalized.endswith("FF") else normalized


def source_reference(prototype: dict, resources: dict) -> dict:
    source = {key: prototype.get(key) for key in ("source", "sprite", "icon", "resources", "components")}
    for appearance in (prototype.get("sprite"), prototype.get("icon")):
        if not appearance:
            continue
        for layer in appearance.get("layers") or [appearance]:
            if not isinstance(layer, dict) or layer.get("visible") is False:
                continue
            state = layer.get("state")
            reference = layer.get("rsi", layer.get("sprite", appearance.get("sprite")))
            if not isinstance(reference, str) or state is None:
                continue
            reference = art_inventory.texture_reference(reference)
            metadata = resources.get(reference, {})
            state_metadata = next((item for item in metadata.get("states", [])
                                   if item["name"] == str(state) and item.get("imageExists")), None)
            if state_metadata:
                size = metadata.get("size", {}) or {}
                source["preview"] = {"url": "/resources" + quote(reference + "/" + str(state) + ".png", safe="/"),
                                     "resource": reference + "/" + str(state) + ".png",
                                     "state": str(state), "frameSize": [size.get("x", 32), size.get("y", 32)],
                                     "directions": state_metadata.get("directions", 1),
                                     "animated": state_metadata.get("animated", False),
                                     "spriteTint": normalize_tint(appearance.get("color", "#FFFFFF")),
                                     "layerTint": normalize_tint(layer.get("color", "#FFFFFF"))
                                     if layer is not appearance else "#FFFFFF"}
                return source
    return source


def sampled_color(image: Image.Image, tints: tuple[str, ...] = ()) -> str:
    """Alpha-weighted mean of source pixels, multiplied by declared default tints."""
    channels = [0.0, 0.0, 0.0]
    alpha_sum = 0
    for red, green, blue, alpha in struct.iter_unpack("BBBB", image.convert("RGBA").tobytes()):
        alpha_sum += alpha
        for index, channel in enumerate((red, green, blue)):
            channels[index] += channel * alpha
    if not alpha_sum:
        return "#00000000"
    channels = [channel / alpha_sum for channel in channels]
    for tint in tints:
        color = ImageColor.getcolor(normalize_tint(tint), "RGBA")
        channels = [channel * color[index] / 255 for index, channel in enumerate(channels)]
    return "#" + "".join(f"{min(255, max(0, round(channel))):02X}" for channel in channels)


def enrich_materials(scene: dict, root: Path) -> None:
    errors = []
    from planet_tile_edges import compose, data_url
    for entry in scene["tilePalette"].values():
        if spec := entry.get("edgeComposition"):
            image = compose(root,spec)
            entry.update(textureUrl=data_url(image),variantColors=[sampled_color(image)],color=sampled_color(image))
            continue
        reference = entry.get("sprite")
        if not isinstance(reference, str):
            continue
        path = art_inventory.resource_path(root, art_inventory.texture_reference(reference))
        if path is None:
            errors.append({"tile": entry["prototype"], "error": "Missing tile texture " + reference})
            continue
        try:
            with Image.open(path) as image:
                variants = int(entry.get("variants") or 1)
                if image.height != 32 or image.width != 32 * variants:
                    raise ValueError(f"Tile sprite dimensions {image.size} do not match 32x32 variant strip")
                entry["variantColors"] = [sampled_color(image.crop((index * 32, 0, (index + 1) * 32, 32)))
                                          for index in range(variants)]
                entry["color"] = entry["variantColors"][0]
                entry["textureUrl"] = "/resources" + quote(art_inventory.texture_reference(reference), safe="/")
                entry["colorMethod"] = "alpha-weighted source sprite mean; per-variant colors retained"
        except (OSError, ValueError) as error:
            errors.append({"tile": entry["prototype"], "error": str(error)})
    for prototype_id, source in scene["sourceReferences"].items():
        preview = source.get("preview")
        if not preview:
            continue
        path = art_inventory.resource_path(root, preview["resource"])
        if path is None:
            continue
        try:
            with Image.open(path) as image:
                width, height = preview["frameSize"]
                source["color"] = sampled_color(image.crop((0, 0, width, height)),
                                                 (preview["spriteTint"], preview["layerTint"]))
                source["colorMethod"] = ("first reference frame alpha-weighted mean with prototype sprite/layer tint; "
                                         "not a composite of all sprite layers")
        except (OSError, ValueError) as error:
            errors.append({"prototype": prototype_id, "error": str(error)})
    scene["diagnostics"]["materialErrors"] = errors
    scene["diagnostics"]["limitations"].append("Floor and fallback colors are sampled averages; they approximate source textures.")


def fold_reference_state(components: dict, folded: bool) -> str | None:
    """Find an unambiguous visible source layer even when the matching 3D pose is missing."""
    if not isinstance(folded, bool):
        return None
    rules = components.get('GenericVisualizer', {}).get('visuals', {}).get('enum.FoldedVisuals.State', {})
    states = []
    for layer in components.get('Sprite', {}).get('layers', []):
        for key in layer.get('map', []):
            options = rules.get(key, {})
            values = options.get(folded, options.get(str(folded).lower(), {}))
            if values.get('visible') is True and isinstance(layer.get('state'), str):
                states.append(layer['state'])
    return states[0] if len(states) == 1 else None


def resolve_fold_pose(instance: dict, foldable: dict, library: dict) -> bool:
    """Select only a matching authored Foldable pose, retaining the original reference provenance."""
    folded = foldable.get('folded', False)
    instance['folded'] = folded
    model = library.get(instance.get('modelId'))
    original = model
    if model is not None and isinstance(folded, bool):
        # CMU14 - preserve saved fixture clearances.
        if (model['id'] in ('CMU3DMapHeadwearClothingHeadHatBluesoft',
                            'CMU3DMapHeadwearClothingHeadHatBluesoftFlipped') and
                instance.get('matchKind') == 'exact' and model.get('referencePrototype') == instance.get('prototype')):
            # Each cap includes both layers, selected in saved_pose.
            return True
        if model['id'].startswith('CMU3DMapOuterwear') and instance.get('matchKind') == 'exact':
            from author_map_outerwear import FOLDS
            owner = instance.get('prototype')
            if (owner in FOLDS or owner=='CMCoatCOBomber') and model.get('referencePrototype') == owner:
                # The coat changes its visible layer without changing the item.
                return True
        if model.get('folded', False) != folded:
            model = library.get(model.get('alternateFoldModel'))
            if model is not None and model.get('alternateFoldModel') != original['id']:
                model = None
        if model is not None and model.get('folded', False) == folded:
            instance['modelId'] = model['id']
            instance['modelStatus'] = model.get('status', 'draft')
            instance['candidateModelIds'] = [model['id']]
            if model.get('referenceState'):
                instance['referenceState'] = model['referenceState']
            return True
    if original is not None:
        instance['baseModelId'] = original['id']
        instance['modelId'] = None
        instance['matchKind'] = 'unmapped'
    if original is not None or folded:
        instance['unsupportedState'] = 'Folded' if folded is True else 'Unfolded' if folded is False else 'Invalid fold state'
    return False


# CMU14 - preserve saved fixture clearances.
def packed_iv_stand(instance, defaults, record):
    # The IV visualizer can enable reagent0 while folded. This specific layer
    # is completely transparent. Any filled or replaced layer is not covered.
    saved = record['components']
    sprite = defaults.get('Sprite',{})
    return (instance.get('matchKind')=='exact' and instance.get('prototype')=='AU14IVFoldableFolded' and
            not set(saved)-{'Transform','Foldable'} and
            not set(saved.get('Foldable',{}))-{'type','folded'} and
            defaults.get('IVDrip',{}).get('fillPercentage',0)==0 and
            sprite==dict(type='Sprite',sprite='CMU14/Structures/portable_iv_drip.rsi',layers=[
                dict(state='unhooked',map=['unfoldedLayer'],visible=True),
                dict(state='folded',map=['foldedLayer'],visible=False),
                dict(state='reagent0',map=['enum.IVDripVisualLayers.Reagent'],visible=False),
                dict(state='folded',map=['enum.IVDripVisualLayers.Base'],visible=False)]))


def plain_stasis_bag(record: dict, defaults: dict, *, opened=False) -> bool:
    """Check the storage owner and overlays before selecting either empty-bag pose."""
    saved = record['components']
    owners = {'Sprite', 'Appearance', 'GenericVisualizer', 'EntityStorageVisuals', 'HolocardContainer', 'PaperLabel'}
    unread = set(record.get('componentTypes', ())) - saved.keys()
    if record.get('missingComponents') or owners & unread or any(saved.get(key, {}).keys() - {'type'} for key in owners):
        return False
    storage = {**defaults.get('EntityStorage', {}), **saved.get('EntityStorage', {})}
    if storage.get('open', False) is not opened:
        return False
    for source in (defaults, saved):
        containers = source.get('ContainerContainer', {}).get('containers') or {}
        for slot in containers.values():
            if isinstance(slot, dict) and (slot.get('ent') or slot.get('ents')):
                return False
    return True


def choose_focus(instances: list[dict], bounds: list[float], z: float) -> list[float]:
    groups: dict[tuple[int, int], list[dict]] = defaultdict(list)
    for instance in instances:
        if instance["modelId"]:
            x, y, _ = instance["position"]
            groups[(math.floor(x / 24), math.floor(y / 24))].append(instance)
    if groups:
        furniture_terms = ("chair", "table", "bed", "bench", "desk", "locker", "crate", "console", "rack",
                           "bookcase", "couch", "fridge", "vendor", "sink", "toilet", "stool", "cabinet")

        def score(items: list[dict]) -> tuple[int, int, int]:
            models = {item["modelId"] for item in items}
            furniture = {model for model in models if any(term in model.lower() for term in furniture_terms)}
            return len(furniture), len(models), min(len(items), 100)

        selected = max(groups.values(), key=score)
        xs = sorted(item["position"][0] for item in selected)
        ys = sorted(item["position"][1] for item in selected)
        return [xs[len(xs) // 2], ys[len(ys) // 2], z]
    return [(bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2, z]


def in_region(x: float, y: float, region: tuple[float, ...] | None) -> bool:
    return region is None or region[0] <= x < region[2] and region[1] <= y < region[3]


def random_sprite_index(models: list[dict]) -> dict:
    """Exact, conditional references; never treat a random source's default frame as its chosen state."""
    from planet_outdoor_appearance import salvage_litter_variants
    result = salvage_litter_variants(models)
    for model in models:
        for prototype in model.get('randomSpritePrototypes', []):
            variants = result.setdefault(prototype, {})
            key = (model.get('randomSpriteLayer'), model.get('referenceState'))
            if not all(key) or not model.get('referenceRsi'):
                raise ValueError(f"Incomplete random sprite reference on {model['id']}")
            if key in variants:
                raise ValueError(f"Duplicate random sprite reference: {prototype}/{key}")
            variants[key] = model
    return result


def resolve_random_sprite(instance: dict, selected: Any, variants: dict) -> bool:
    """Read both Robust ValueTuple forms. Accept known white layers, including validated Shepherd pairs."""
    reason = 'Random sprite selection is not saved'
    if selected:
        from planet_shep import PROTOTYPE, selected_key
        if instance.get('prototype') == PROTOTYPE:
            key = selected_key(selected,normalize_tint)
            selected = {key[0]:(key[1],None)} if key else None
        reason = 'Unsupported random sprite selection'
        if isinstance(selected, dict) and len(selected) == 1:
            layer, choice = next(iter(selected.items()))
            if isinstance(choice, dict) and len(choice) == 1:
                choice = next(iter(choice.items()))
            if isinstance(choice, (list, tuple)) and len(choice) == 2 and isinstance(choice[0], str):
                state, tint = choice
                instance['randomSpriteState'] = state
                white = tint is None
                try:
                    white = white or normalize_tint(tint) == '#FFFFFF'
                except ValueError:
                    pass
                model = variants.get((layer, state))
                if model is not None and white:
                    instance.update(modelId=model['id'], modelStatus=model.get('status', 'draft'),
                                    matchKind='exact', matchedPrototype=instance['prototype'],
                                    candidateModelIds=[model['id']], referenceState=state)
                    return True
                reason = 'Unsupported random sprite color' if not white else 'Random sprite state has no model'
    if instance.get('modelId'):
        instance['baseModelId'] = instance['modelId']
    instance.update(modelId=None, modelStatus=None, matchKind='unmapped', matchedPrototype=None,
                    candidateModelIds=sorted(model['id'] for model in variants.values()), unsupportedState=reason)
    return False


def viewer_geometry_variants(variants: dict) -> dict:
    # Layout and appearance variants can copy raw YAML parts. JSON consumers need
    # numeric vectors, just like the separately validated model catalog provides.
    return {key: [{**part, **{bound: finite_vector(part[bound], 3)
                             for bound in ('min', 'max') if isinstance(part[bound], str)}}
                  for part in parts] for key, parts in variants.items()}


def scenery_preview_pools(defaults, variants):
    from planet_outdoor_appearance import complete_scenery_variants

    pools = {}
    for prototype, models in variants.items():
        components = defaults.get(prototype, {})
        random_sprite = components.get('RandomSprite', {})
        source = {'id': prototype, 'sprite': components.get('Sprite'), 'randomSpriteChoices': random_sprite.get('available')}
        from planet_shep import PROTOTYPE, weighted_pool
        if prototype == PROTOTYPE:
            pool = weighted_pool(source['sprite'],source['randomSpriteChoices'],models)
            if pool and not random_sprite.get('selected'):
                pools[prototype] = pool
            continue
        if (not random_sprite.get('selected') and source['randomSpriteChoices']
                and complete_scenery_variants(source, models.values())):
            pools[prototype] = sorted(models)
    return pools


def build_scene(header: dict, records: dict[int, dict], inventory: dict, models: list[dict],
                defaults: dict[str, dict] | None = None, *, level: int = 0,
                region: tuple[float, ...] | None = None, limit: int = 0,
                # CMU14 - apply fog preview settings.
                # CMU14 prior: scenery_preview: tuple[int, str] | None = None, camouflage: str | None = 'Jungle') -> dict:
                scenery_preview: tuple[int, str] | None = None, camouflage: str | None = 'Jungle',
                fog_preset: str | None = None, fog_seconds: float = 0.) -> dict:
    # CMU14 - time and preset affect fog only. Saved scenes retain their original walls.
    from planet_fog_snapshot import TIMED, fog_snapshot
    from math import isfinite
    if not isfinite(fog_seconds) or fog_seconds < 0:
        raise ValueError("Fog elapsed seconds must be finite and nonnegative")
    from planet_outdoor_appearance import saved_outdoor_pose, uses_runtime_glass_size, pinned_vine
    # CMU14 - generated children are separate from the saved entity census.
    saved_count = len(records)
    prototypes = {entry["id"]: entry for entry in inventory["prototypes"]}
    by_reference = model_index(models)
    library = {model['id']: model for model in models}
    random_variants = random_sprite_index(models)
    preview_pools = scenery_preview_pools(defaults or {}, random_variants) if scenery_preview else {}
    # CMU14 - resolve seeded spawn transforms before region and elevation tests.
    if scenery_preview is not None:
        from planet_tree_preview import preview_trees
        records = preview_trees(records, defaults or {}, scenery_preview, finite_vector)
        # CMU14 - both inherited spawners run before the saved marker is removed.
        from planet_pot_preview import expand
        records = expand(records, defaults or {}, scenery_preview, prototypes)
        # CMU14 - preview only the guaranteed anchored child of a timed fog marker.
        from planet_fog_preview import preview_fog
        records = preview_fog(records, defaults or {}, prototypes, finite_vector, header, decode_chunk)
        # A single-map catalogue may contain only the marker.
        for row in records.values():
            if row.get("treeMarker"):
                child = row["prototype"]
                prototypes.setdefault(child, {"id": child, "classification": "visual"})
    transforms = WorldTransforms(records, defaults)
    hidden = hidden_container_entities(records)
    from hunter_loadout_placement import loadout_poses
    loadouts = loadout_poses(records, prototypes, library, transforms, hidden)
    map_roots = set(header.get("maps", []))
    if not map_roots and header.get("meta", {}).get("category") == "Grid":
        # Standalone grids are saved as orphans until the loader puts them on a live map.
        map_roots = set(header.get("grids", [])) & set(header.get("orphans", []))
    if not map_roots:
        map_roots = {uid for uid, record in records.items() if "Map" in record["components"]}
    exclusions: Counter[str] = Counter()
    errors: list[dict] = []
    state_counts: Counter[str] = Counter()
    instances = []
    referenced_prototypes = set()
    matches = {prototype_id: match_model(prototype, by_reference) for prototype_id, prototype in prototypes.items()}
    sprite_overrides = 0
    door_poses: Counter[str] = Counter()
    fold_poses: Counter[str] = Counter()
    random_poses: Counter[str] = Counter()
    sprite_poses: Counter[str] = Counter()
    from subfloor_visibility import DISPOSAL_PIPES, PROTOTYPES as subfloor_prototypes, SubfloorVisibility
    from cable_network_states import PROTOTYPES as cables, CableNetwork, resolve as resolve_cable
    from gas_pipe_network import PROTOTYPES as gas_pipes, GasPipeNetwork, resolve as resolve_gas_pipe
    from binary_pump_states import OWNERS as binary, resolve as resolve_binary
    # CMU14 - preserve saved fixture clearances.
    from gas_port_states import PORTS, resolve as resolve_port
    hunter_pipes = {p for m in library.values() if m['id'].startswith('CMU3DMapHunterPipe')
                    for p in m['sourcePrototypes']}
    subfloor_prototypes = subfloor_prototypes | PORTS | hunter_pipes
    gas_network = None
    cable_network = None
    subfloor_owner = SubfloorVisibility(header, records, defaults or {},
        {entry['id']: entry for entry in inventory.get('tiles', [])}, transforms, decode_chunk,
        inventory.get('mapTileMigrations', {}))
    subfloor_hidden, subfloor_unknown, disposal_exposed = [], {}, []
    deployables = {ref for m in library.values() if m['id'].startswith('CMU3DDeployableCMUMohawk')
                   for ref in m['sourcePrototypes']}
    # SubFloorHide can reveal a prototype whose initial Sprite is invisible. Keep
    # unmodeled exposed fixtures in placement reports even without an appearance resolver.
    pending_subfloors = {proto for proto, row in prototypes.items()
                         if row.get('classification') == 'hidden' and 'SubFloorHide' in row.get('components', ())
                         and proto not in subfloor_prototypes and proto not in SCRUBBERS and proto not in deployables}
    runtime_visibility = subfloor_prototypes.union(deployables, SCRUBBERS, pending_subfloors)
    # CMU14 - preserve saved fixture clearances.
    # CMU14 prior: tile_controls_sprite = pending_subfloors.union(cables, DISPOSAL_PIPES, gas_pipes, binary)
    tile_controls_sprite = pending_subfloors.union(cables, DISPOSAL_PIPES, gas_pipes, binary, PORTS)
    for uid, record in sorted(records.items()):
        prototype_id = record["prototype"]
        # CMU14 - the source preset check precedes timer expiry.
        fog_fields = None
        if prototype_id in TIMED and (fog_preset is not None or fog_seconds or record.get("fogMarker")):
            reason, fog_fields = fog_snapshot(record, defaults or {}, fog_preset, fog_seconds)
            if reason:
                exclusions[reason] += 1
                continue
        # CMU14 - the selected inner tree group can produce no entity.
        if record.get("emptyTreeRoll"):
            exclusions["empty_tree_preview"] += 1
            continue
        prototype = prototypes.get(prototype_id)
        category = prototype.get("classification", "unresolved") if prototype else "anonymous" if not prototype_id else "unresolved"
        if prototype_id in deployables:
            sprite = {**(defaults or {}).get(prototype_id, {}).get('Sprite', {}),
                      **record['components'].get('Sprite', {})}
            layers = sprite.get('layers', [])
            if (len(layers)==1 and layers[0].get('visible') is False and
                    not record['components'].get('Appearance', {}).get('data')):
                exclusions['retracted_mohawk_equipment'] += 1
                continue
        if category != "visual" and not (category == 'hidden' and prototype_id in runtime_visibility):
            exclusions[category] += 1
            continue
        if uid in hidden:
            exclusions["hidden_container"] += 1
            continue
        override = record["components"].get("Sprite")
        if override and override.get("visible") is False and prototype_id not in tile_controls_sprite:
            exclusions["instance_hidden"] += 1
            continue
        try:
            x, y, yaw, map_root = transforms.resolve(uid)
        except TransformError as error:
            exclusions["invalid_transform"] += 1
            if len(errors) < 100:
                errors.append({"id": uid, "prototype": prototype_id, "error": str(error)})
            continue
        if map_root not in map_roots:
            exclusions["nullspace_or_orphan"] += 1
            continue
        if uid in loadouts and loadouts[uid] is None:
            exclusions["merged_loadout_section"] += 1
            continue
        loadout = loadouts.get(uid)
        if not in_region(x, y, region) and not (loadout and any(in_region(*p, region) for p in loadout[1])):
            exclusions["outside_region"] += 1
            continue
        hunter_port = False
        pending_subfloor = prototype_id in pending_subfloors
        if pending_subfloor or prototype_id in subfloor_prototypes:
            if pending_subfloor and 'Sprite' in record.get('missingComponents', ()):
                exclusions['instance_hidden'] += 1
                continue
            # CMU14 - preserve saved fixture clearances.
            # CMU14 prior: layers = ['enum.SubfloorLayers.FirstLayer'] if prototype_id in binary else []
            layers = ['enum.SubfloorLayers.FirstLayer'] if prototype_id in binary or prototype_id in PORTS else []
            if pending_subfloor:
                settings = {**(defaults or {}).get(prototype_id, {}).get('SubFloorHide', {}),
                            **record['components'].get('SubFloorHide', {})}
                layers = settings.get('visibleLayers') or []
            visible, reason, tile_id = subfloor_owner.check(uid, always_visible_layers=layers)
            if visible is False and not layers:
                exclusions['source_subfloor_hidden'] += 1
                subfloor_hidden.append(dict(id=uid, prototype=prototype_id, tile=tile_id, reason=reason))
                continue
            if visible is None:
                subfloor_unknown[uid] = reason
            elif (pending_subfloor and layers == ['enum.SubfloorLayers.FirstLayer'] and
                  transforms.local(uid).get('anchored') is True and
                  prototype_id == 'CMUHunterShipPlacedGasPortMapConnectorNorth' and
                  matches[prototype_id].get('modelId') == 'CMU3DHunterOxygenPort'):
                # The opaque connector covers every north pipe pixel on exposed plating too.
                hunter_port = True
                pending_subfloor = False
            elif prototype_id in DISPOSAL_PIPES:
                disposal_exposed.append(dict(id=uid, prototype=prototype_id, tile=tile_id, reason=reason))
            elif pending_subfloor:
                subfloor_unknown[uid] = ('Exposed fixture has no source appearance resolver' if visible else
                                         'Covered fixture has independently controlled sprite layers')
        if limit and len(instances) >= limit:
            exclusions["instance_limit"] += 1
            continue
        instance = {"id": uid, "prototype": prototype_id, "position": [round(x, 6), round(y, 6), level],
                    "yaw": round(yaw, 9), **matches[prototype_id]}
        # CMU14 - saved material artwork
        if prototype_id in ('MaterialHideBear','MaterialHideCorgi'):
            from stock_hide_states import selected as select_hide
            hide = select_hide(prototype_id,record['components'])
            if hide in library:
                instance.update(modelId=hide, matchedPrototype=prototype_id, matchKind='exact',
                                modelStatus=library[hide].get('status','draft'), candidateModelIds=[hide],
                                referenceState=library[hide]['referenceState'])
        if loadout:
            model = library[loadout[0]]
            instance.update(modelId=model['id'], matchedPrototype=prototype_id, matchKind='exact',
                            modelStatus=model.get('status', 'draft'), candidateModelIds=[model['id']],
                            referenceState=model['referenceState'], loadoutSectionPositions=loadout[1])
        if "savedPrototype" in record:
            instance["savedPrototype"] = record["savedPrototype"]
        if pending_subfloor:
            instance.update(baseModelId=instance.get('modelId'), modelId=None, modelStatus=None,
                            matchKind='unmapped', unsupportedState='Subfloor visibility: ' + subfloor_unknown[uid])
            # CMU14 - saved map fixtures.
            instances.append(instance)
            referenced_prototypes.add(prototype_id)
            continue
        if (prototype_id == "Mannequin" and instance.get("modelId") and
                (record.get("missingComponents") or set(record["components"]) - {"Transform"})):
            instance.update(baseModelId=instance["modelId"], modelId=None, modelStatus=None,
                            matchKind="unmapped", unsupportedState="Display form requires the empty stock inventory")
            instances.append(instance)
            referenced_prototypes.add(prototype_id)
            continue
        if instance.get("modelId") == "CMU3DPlanetRMCLazarusLandingSignFixed":
            parent = transforms.local(uid).get("parent")
            c,s = math.cos(yaw),math.sin(yaw)
            on_platform = set()
            mount = None
            for other, neighbor in records.items():
                host = neighbor["prototype"]
                if host not in ("CMTableReinforced","CMPlatform") or other in hidden or transforms.local(other).get("parent")!=parent:
                    continue
                if "Sprite" in neighbor.get("missingComponents",()) or neighbor["components"].get("Sprite",{}).get("visible") is False:
                    continue
                try:
                    tx,ty,angle,_ = transforms.resolve(other)
                except TransformError:
                    continue
                hx,hy = c*(tx-x)+s*(ty-y),-s*(tx-x)+c*(ty-y)
                if host=="CMTableReinforced" and math.hypot(hx,hy+1)<.01:
                    mount = "Counter"
                    break
                if host=="CMPlatform" and math.cos(angle-yaw)<-.99999:
                    # Both feet must sit within the painted north lip at .39.
                    shoe_y = finite_vector(library[instance["modelId"]]["groundOffset"])[1]+8/32-.39
                    if .37<shoe_y-hy<.46:
                        on_platform.update(f for f in (-15.5/32,15/32) if abs(f-hx)<.46)
            if mount is None and len(on_platform)==2:
                mount = "Platform"
            if mount and (mounted:=instance["modelId"]+mount) in library:
                instance.update(modelId=mounted,candidateModelIds=[mounted])
        saved_outdoor_pose(instance, override or {}, library)
        # CMU14 - preserve saved mineral colors.
        if prototype_id.startswith("RMCRockColourable") and "SpriteColor" in record["components"]:
            from planet_rock_colors import saved_rock_color
            saved_rock_color(instance, record["components"]["SpriteColor"], library, normalize_tint)
        random_applied = False
        if prototype_id in random_variants:
            # Selected is instance state, not the prototype's default Sprite layer or random pool.
            saved_random = record['components'].get('RandomSprite', {})
            selected = saved_random.get('selected')
            if not selected and (fixed := pinned_vine(prototype_id, override, saved_random)):
                selected = fixed
                instance['outdoorPresentation'] = 'single allowed vine state'
            previewed = (prototype_id in preview_pools and ('selected' not in saved_random or selected == {})
                         and not saved_random.keys() - {'type', 'selected'}
                         and (not override or uses_runtime_glass_size(prototype_id, override))
                         and not record.get('postMapInit') and 'Appearance' not in record['componentTypes']
                         and not {'RandomSprite', 'Sprite'}.intersection(record.get('missingComponents', ())))
            if previewed:
                seed, path = scenery_preview
                identity = json.dumps([seed, path, uid, prototype_id]).encode()
                choices = preview_pools[prototype_id]
                layer, state = choices[int.from_bytes(hashlib.sha256(identity).digest(), 'big') % len(choices)]
                if prototype_id == 'CMUShepTreeLarge':
                    selected = {'body': (layer,None), 'foliage': (state,None)}
                else:
                    selected = {layer: (state, None)}
            random_applied = resolve_random_sprite(instance, selected, random_variants[prototype_id])
            if previewed:
                instance.update(matchKind='scenery-preview', sceneryPreviewSeed=seed)
                random_poses['seededPreview'] += 1
            else:
                random_poses['modeled' if random_applied else instance['unsupportedState']] += 1
        base_door = (defaults or {}).get(prototype_id, {}).get('Door')
        saved_door = record['components'].get('Door')
        door_applied = False
        if base_door is not None or saved_door is not None:
            # CMU14 prior: door_applied = resolve_door_pose(instance, {**(base_door or {}), **(saved_door or {})}, library)
            # CMU14 - a saved resin transition uses the original hive layers.
            from xeno_states import resin_pose
            door_applied = resin_pose(instance, library.get(instance.get('modelId')),
                                      (defaults or {}).get(prototype_id, {}), record['components'])
            if not door_applied:
                door_applied = resolve_door_pose(instance, {**(base_door or {}), **(saved_door or {})}, library)
            door_poses[('modeled' if door_applied else 'unmodeled') + instance['doorState']] += 1
        base_fold = (defaults or {}).get(prototype_id, {}).get('Foldable')
        saved_fold = record['components'].get('Foldable')
        fold_applied = False
        if base_fold is not None or saved_fold is not None:
            fold_applied = resolve_fold_pose(instance, {**(base_fold or {}), **(saved_fold or {})}, library)
            # CMU14 - preserve saved fixture clearances.
            if (fold_applied and instance['modelId']=='CMU3DMapFoldedIV' and
                    not packed_iv_stand(instance,(defaults or {}).get(prototype_id,{}),record)):
                instance.update(baseModelId=instance['modelId'],modelId=None,modelStatus=None,
                                candidateModelIds=[],matchKind='unmapped',
                                unsupportedState='IV stand needs an empty folded sprite')
                fold_applied = False
            if fold_applied and instance['modelId'].startswith(('CMU3DMapFieldBed',
                    'CMU3DHunterShelfCMUHunterShipPlacedRollerBedSpawnFoldedBedroll')):
                from field_bed_states import matches as bed_matches
                if not bed_matches(instance, library[instance['modelId']], (defaults or {}).get(prototype_id,{}), record):
                    instance.update(baseModelId=instance['modelId'], modelId=None, modelStatus=None,
                                    candidateModelIds=[], matchKind='unmapped',
                                    unsupportedState='Field bed requires the original fold, strap and beacon layers')
                    fold_applied = False
            if instance.get('modelId') in ('CMU3DMapBodyBag', 'CMU3DMapBodyBagFolded', 'CMU3DMapThermalTarpFolded'):
                bag_defaults = (defaults or {}).get(prototype_id, {})
                tarp = instance['modelId'] == 'CMU3DMapThermalTarpFolded'
                owners = ('RMCThermalTarpV2Folded',) if tarp else ('CMBodyBag', 'CMBodyBagFolded', 'RMCBodyBagOpen')
                exact = instance.get('matchKind') == 'exact' and prototype_id in owners
                if (exact and instance['modelId'] == 'CMU3DMapBodyBag' and 'CMU3DMapBodyBagOpen' in library and
                        plain_stasis_bag(record, bag_defaults, opened=True)):
                    instance.update(modelId='CMU3DMapBodyBagOpen', candidateModelIds=['CMU3DMapBodyBagOpen'],
                                    referenceState='bodybag_open')
                elif not exact or not plain_stasis_bag(record, bag_defaults) or (tarp and
                        'RMCPassiveStealth' in record['components']):
                    instance.update(baseModelId=instance['modelId'], modelId=None, modelStatus=None,
                                    candidateModelIds=[], matchKind='unmapped',
                                    unsupportedState='Medical bag requires live storage or visual layers')
                    fold_applied = False
            if (fold_applied and instance.get('matchKind') == 'exact' and prototype_id in ('CMStasisBag', 'CMStasisBagFolded')
                    and instance['modelId'] == 'CMU3DInteriorCMStasisBag' and 'CMU3DMapStasisBagOpen' in library
                    and plain_stasis_bag(record, (defaults or {}).get(prototype_id, {}), opened=True)):
                instance.update(modelId='CMU3DMapStasisBagOpen', candidateModelIds=['CMU3DMapStasisBagOpen'],
                                referenceState='bodybag_open')
            if (fold_applied and instance.get('matchKind') == 'exact' and prototype_id == 'CMPortableSurgicalBed' and
                    instance['modelId'] == 'CMU3DPortableSurgicalBedCloud'):
                strapped = record['components'].get('Strap', {}).get('buckledEntities', [])
                if strapped:
                    alternate = 'CMU3DMapOccupiedSurgicalBed'
                    owners = {'Sprite', 'Appearance', 'GenericVisualizer'}
                    unread = set(record['componentTypes']) - record['components'].keys()
                    clean = not (record.get('missingComponents') or owners & unread or any(
                        record['components'].get(key, {}).keys() - {'type'} for key in owners))
                    if clean and alternate in library and isinstance(strapped, list) and all(
                            isinstance(child, int) and records.get(child, {}).get('components', {}).get('Buckle', {}).get('buckledTo') == uid
                            for child in strapped):
                        instance.update(modelId=alternate, candidateModelIds=[alternate], referenceState='surgical_up')
                    else:
                        instance.update(baseModelId=instance['modelId'], modelId=None, modelStatus=None,
                                        candidateModelIds=[], matchKind='unmapped',
                                        unsupportedState='Unverified surgical bed occupant or buckle layers')
                        fold_applied = False
            if (instance.get('modelId') in ('CMU3DInteriorCMStasisBag', 'CMU3DInteriorCMStasisBagFolded') and
                    (prototype_id not in ('CMStasisBag', 'CMStasisBagFolded') or
                     not plain_stasis_bag(record, (defaults or {}).get(prototype_id, {})))):
                instance.update(baseModelId=instance['modelId'], modelId=None, modelStatus=None,
                                candidateModelIds=[], matchKind='unmapped',
                                unsupportedState='Stasis bag requires its storage or overlay appearance')
                fold_applied = False
            if not fold_applied and (reference := fold_reference_state((defaults or {}).get(prototype_id, {}), instance['folded'])):
                instance['referenceState'] = reference
            fold_poses[('modeled' if fold_applied else 'unmodeled') + ('Folded' if instance['folded'] else 'Unfolded')] += 1
        if (model := library.get(instance.get('modelId'))) and 'anchored' in model:
            from disposal_pipe_states import select_saved
            selected, reason = select_saved(model, library, (defaults or {}).get(prototype_id, {}), record['components'])
            if selected is None or instance.get('matchKind') != 'exact' or prototype_id != model.get('referencePrototype'):
                instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                    unsupportedState=reason or 'Anchor model requires an exact audited source')
            else:
                instance.update(modelId=selected['id'], modelStatus=selected.get('status', 'draft'),
                    candidateModelIds=[selected['id']], anchored=selected['anchored'])
        if (model := library.get(instance.get('modelId'))) and is_cabinet(model):
            selected = select_cabinet(instance,model,library,(defaults or {}).get(prototype_id,{}),record,records)
            if selected is None:
                instance.update(baseModelId=model['id'],modelId=None,matchKind='unmapped',
                                unsupportedState='Fire cabinet door or contents could not be established')
            else:
                instance.update(modelId=selected['id'],candidateModelIds=[selected['id']])
        if (instance.get('modelId') or '').startswith('CMU3DMapShipCameraSweep'):
            from ship_camera_states import select as select_camera
            target = select_camera(instance,(defaults or {}).get(prototype_id,{}),record,library)
            if target:
                instance.update(modelId=target,candidateModelIds=[target])
            else:
                instance.update(baseModelId=instance['modelId'],modelId=None,modelStatus=None,matchKind='unmapped',
                                unsupportedState='Camera requires its mapped surveillance layer and known source state')
        if instance.get('modelId') == 'CMU3DMapColonyCameraSouth':
            from ship_camera_states import colony_source
            if not colony_source(instance,(defaults or {}).get(prototype_id,{}),record):
                instance.update(baseModelId=instance['modelId'],modelId=None,modelStatus=None,matchKind='unmapped',
                                unsupportedState='Colony camera requires its mapped surveillance layer')
        if (prototype_id == 'CMBarricadeMetal' and instance.get('matchKind') == 'exact' and
                record['components'].get('Barbed', {}).get('isBarbed') is True and 'CMU3DWiredMetalClosedSouth' in library):
            instance.update(modelId='CMU3DWiredMetalClosedSouth',candidateModelIds=['CMU3DWiredMetalClosedSouth'])
        if prototype_id=='CMSheetPlasteel1':
            from kevlon_roll import PREFIX, selected as roll_selected
            if roll_selected(instance,record['components']) and PREFIX+'South' in library:
                instance.update(modelId=PREFIX+'South',candidateModelIds=[PREFIX+'South'],referenceState='kevlon_roll')
        if (prototype_id=='AU14AllianceConsoleGovfor' and instance.get('matchKind')=='exact' and
                instance.get('modelId')=='CMU3DFactionTerminalSouth' and 'CMU3DShipAllianceSouth' in library):
            instance.update(modelId='CMU3DShipAllianceSouth',candidateModelIds=['CMU3DShipAllianceSouth'],referenceState='terminal')
        if prototype_id == "RMCColourableRugRed" and override:
            from planet_floor_rugs import select_hide
            select_hide(instance, override, library)
        if prototype_id == "CMCatwalk" and override:
            from planet_mining_tracks import select_track
            select_track(instance, override, library)
        resolve_direction(instance, library)
        if (model := library.get(instance.get('modelId'))) and model['id'].startswith(
                ('CMU3DPrintedAU14WallFlag','CMU3DPrintedRMCOverheadBillboard','CMU3DPrintedRMCOverheadRoadsign','CMU3DPrintedRMCBannerTSE')):
            from printed_mount_states import resolve as resolve_printed_mount
            source = (defaults or {}).get(prototype_id,{'Sprite':prototype.get('sprite') or {}})
            resolve_printed_mount(instance,model,source,record)
        if prototype_id == 'BlastDoor' and instance.get('matchKind') == 'exact' and 'CMU3DBosenmoriBlastGateWest' in library:
            replacement = {k:v for k,v in record['components'].get('Sprite',{}).items() if k != 'type'}
            if replacement == {'sprite':'_RMC14/Structures/Walls/bunker.rsi','layers':[{'state':'gate_west'}]}:
                instance.update(modelId='CMU3DBosenmoriBlastGateWest',candidateModelIds=['CMU3DBosenmoriBlastGateWest'],
                                referenceState='gate_west',sourceDirection=0)
        if (model := library.get(instance.get('modelId'))) and model.get('foldingBarricadeLayers'):
            from architecture_barricade_pose import folding_metal_pose
            if not folding_metal_pose(instance,model,(defaults or {}).get(prototype_id,{}),record['components']):
                instance.update(baseModelId=model['id'],modelId=None,matchKind='unmapped',
                                unsupportedState='Folding barricade requires live damage or overlay state')
        if (model := library.get(instance.get('modelId'))) and model.get('emptyHullMount'):
            from empty_utility_mount import resolve_hull
            resolve_hull(instance, model, (defaults or {}).get(prototype_id,{}), record['components'])
        if (model := library.get(instance.get('modelId'))) and model.get('emptyUtilityMount'):
            from empty_utility_mount import resolve_scene_pose
            source = {} if record.get('missingComponents') else (defaults or {}).get(prototype_id, {})
            resolve_scene_pose(instance, model, source, record['components'])
        if (model := library.get(instance.get('modelId'))) and model['id'] in ('CMU3DMapWashbasinStem','CMU3DMapWashbasinWall'):
            from washbasin_states import dry_basin
            if not dry_basin(model, instance, (defaults or {}).get(prototype_id, {}), record):
                instance.update(baseModelId=model['id'], modelId=None, modelStatus=None, matchKind='unmapped',
                                unsupportedState='Washbasin requires its stock bowl and an empty drain buffer')
        if (model := library.get(instance.get('modelId'))) and model['id'].startswith('CMU3DMapTubeHousing'):
            from light_states import resolve_housing
            resolve_housing(instance, model, (defaults or {}).get(prototype_id, {}), record)
        if (model := library.get(instance.get('modelId'))) and model.get('solutionAppearance'):
            from solution_glass_states import resolve_scene_pose
            resolve_scene_pose(instance, model, (defaults or {}).get(prototype_id, {}), record['components'], normalize_tint)
        if (model := library.get(instance.get('modelId'))) and model.get('chargerAppearance'):
            from charger_states import resolve_scene_pose
            resolve_scene_pose(instance, model, (defaults or {}).get(prototype_id, {}), record['components'],
                               normalize_tint, records, defaults or {})
        if (model := library.get(instance.get('modelId'))) and model.get('reagentTankAppearance'):
            from reagent_tank_states import resolve_scene_pose
            default_components = (defaults or {}).get(prototype_id, {})
            if 'Sprite' not in default_components:
                default_components = {**default_components, 'Sprite': prototype.get('sprite') or {}}
            resolve_scene_pose(instance, model, default_components, record['components'], normalize_tint)
        if (model := library.get(instance.get('modelId'))) and model.get('spriteStates'):
            from sprite_states import resolve_scene_pose, vector2
            if (model['id']=='CMU3DMapFirstAidCase' and instance.get('matchKind')=='exact' and
                    prototype_id=='CMFirstAidKitFilled' and 'CMU3DMapFirstAidWallCase' in library):
                try:
                    wall_offset = vector2(record['components'].get('Sprite',{}).get('offset',(0,0)))
                except (ValueError,TypeError):
                    wall_offset = None
                if wall_offset == (0,.875):
                    model = library['CMU3DMapFirstAidWallCase']
                    instance.update(modelId=model['id'],candidateModelIds=[model['id']])
            if 'anchored' in model:
                from disposal_pipe_states import resolve_scene_pose as resolve_disposal
            default_components = (defaults or {}).get(prototype_id, {})
            if 'Sprite' not in default_components:
                default_components = {**default_components, 'Sprite': prototype.get('sprite') or {}}
            if hunter_port:
                default_components = {**default_components,'Sprite':{**default_components['Sprite'],'visible':True}}
            if 'anchored' in model:
                applied = resolve_disposal(instance, model, default_components, record['components'], normalize_tint,
                                           exposed=prototype_id in DISPOSAL_PIPES and uid not in subfloor_unknown)
            elif model['id']=='CMU3DMapMusicBoxSelector':
                from music_box_states import saved_state as saved_jukebox
                applied=saved_jukebox(instance,model,default_components,record,library)
            elif model['id']=='CMU3DShipFreezer':
                from architecture_freezer_states import resolve as resolve_freezer
                applied=resolve_freezer(instance,model,default_components,record,library,normalize_tint)
            elif model['id']=='CMU3DMapAirScrubber' or model.get('referencePrototype') in ('CMVentPump','GasPassiveVent','GasVentPump','CMUOutletInjector','GasFilter','GasMixer','CMUGasMixerFlipped'):
                applied=resolve_scrubber(instance,model,default_components,record,subfloor_owner,library,normalize_tint)
            elif model['id'] in AREA_POWER_MODELS:
                applied = resolve_area_power(instance,model,default_components,record)
            elif loadout or is_cabinet(model):
                applied = True
                instance.update(spriteState=model['referenceState'],spriteFrame=0,referenceState=model['referenceState'],
                                spriteStateTint='#FFFFFF')
            elif model['id'] in ('CMU3DMapUniversalRecorder','CMU3DMapRegulationTape'):
                from recorder_states import resolve as resolve_recorder
                applied=resolve_recorder(instance,model,default_components,record,normalize_tint)
            elif model['id'] == 'CMU3DPaperBin':
                from paper_tray_states import resolve as resolve_tray
                applied = resolve_tray(instance, model, default_components, record, records, defaults or {}, normalize_tint)
            elif model['id'] in ('CMU3DShopSpaceVillainArcade','CMU3DShopBlockGameArcade'):
                from shop_arcade_states import resolve as resolve_arcade
                applied=resolve_arcade(instance,model,default_components,record,normalize_tint)
            elif (model['id'] in ('CMU3DShipEquipmentVendor','CMU3DMapCashSnackVendor') or model['id'].startswith('CMU3DMapCigaretteVendor') or
                  model['id'].startswith('CMU3DShopCabinet') and 'normal-unshaded' in model['spriteStates']):
                from cigarette_vendor_states import resolve as resolve_cigarettes
                applied = resolve_cigarettes(instance,model,default_components,record,normalize_tint)
            # CMU14 - preserve saved fixture clearances.
            elif model['id'].startswith('CMU3DMapPressureVessel'):
                from pressure_vessel_states import resolve as resolve_pressure_vessel
                applied = resolve_pressure_vessel(instance, model, default_components, record, normalize_tint)
            elif model['id'].startswith('CMU3DMapGasCanister'):
                from gas_canister_states import resolve as resolve_canister
                applied = resolve_canister(instance, model, default_components, record, normalize_tint)
            elif model['id'] == 'CMU3DMapEmptySMES':
                from smes_states import resolve as resolve_smes
                applied = resolve_smes(instance, model, default_components, record, normalize_tint)
            elif model['id']=='CMU3DWallIntercom':
                from intercom_states import resolve as resolve_intercom
                applied = resolve_intercom(instance,model,default_components,record,normalize_tint)
            elif model['id'] == 'CMU3DMapStationBeacon':
                from beacon_states import resolve as resolve_beacon
                applied = resolve_beacon(instance, model, default_components, record)
            elif model['id'].startswith('CMU3DMapPrintedBook'):
                from book_states import resolve as resolve_book
                applied = resolve_book(instance,model,default_components,record)
            elif (model['id'] in ('CMU3DMapMedicCarryBag', 'CMU3DMapMedicCarryBelt') or
                  model['id'].startswith('CMU3DMapFieldBelt') or
                  model['id'].startswith('CMU3DMapCarryBag') and 'closed' in model['spriteStates']):
                from medic_belt_states import resolve as resolve_belt
                applied = resolve_belt(instance, model, default_components, record, camouflage, normalize_tint, library)
            # CMU14 - portable tanks.
            elif model['id'].startswith('CMU3DMapPortableAir'):
                from portable_tank_states import resolve as resolve_tank
                applied = resolve_tank(instance, model, default_components, record, normalize_tint)
            # CMU14 - folded uniforms.
            elif model['id'] == 'CMU3DMapFoldedUniformJungle':
                from folded_uniform_states import resolve as resolve_uniform
                applied = resolve_uniform(instance, model, default_components, record, camouflage, normalize_tint, library)
            elif model['id'] == 'CMU3DMapMarineGasMask':
                from field_optics_states import resolve_gas_mask
                applied = resolve_gas_mask(instance, model, default_components, record, camouflage, normalize_tint, library)
            elif model['id'] in FIELD_OPTICS:
                applied = resolve_optics(instance, model, default_components, record, camouflage, normalize_tint)
            elif model['id'].startswith(('CMU3DMapStationTube','CMU3DMapSmallWallLight')) or model['id']=='CMU3DMapSmallPostLight':
                from station_tube_states import resolve as resolve_station_tube
                applied = resolve_station_tube(instance,model,default_components,record,normalize_tint)
            elif model['id'] in CAMPFIRE_MODELS:
                applied = resolve_campfire(instance,model,default_components,record,library,normalize_tint)
            elif model['id'] in STORAGE_CASE_MODELS:
                applied = resolve_storage_case(instance, model, default_components, record['components'], record.get('missingComponents'))
            elif prototype_id in cables:
                if cable_network is None:
                    cable_network = CableNetwork(records, defaults or {}, transforms)
                applied = resolve_cable(instance, model, default_components, record['components'], cable_network, normalize_tint)
            elif model['id'].startswith('CMU3DMapPocket'):
                from pocket_pack_states import resolve as resolve_pocket
                applied = resolve_pocket(instance, model, default_components, record, normalize_tint)
            elif prototype_id in ('RMCLighter', 'RMCZippo', 'RMCZippoGold'):
                from lighter_states import resolve as resolve_lighter
                applied = resolve_lighter(instance, model, default_components, record, normalize_tint, scenery_preview)
                if prototype_id == 'RMCLighter':
                    random_applied = applied
                    random_poses['seededPreview' if instance.get('matchKind') == 'scenery-preview' else
                                 'modeled' if applied else instance['unsupportedState']] += 1
            # CMU14 - preserve saved fixture clearances.
            elif prototype_id in PORTS:
                applied = resolve_port(instance,model,default_components,record,normalize_tint,visible)
            elif prototype_id in binary:
                if gas_network is None:
                    gas_network = GasPipeNetwork(records, defaults or {}, transforms)
                applied = resolve_binary(instance, model, default_components, record, gas_network,
                                         transforms, library, normalize_tint, visible)
            elif prototype_id in gas_pipes:
                if gas_network is None:
                    gas_network = GasPipeNetwork(records, defaults or {}, transforms)
                applied = resolve_gas_pipe(instance, model, default_components, record, gas_network, transforms, library, normalize_tint)
            else:
                applied = resolve_scene_pose(instance, model, default_components, record['components'], normalize_tint)
            if applied and model['id'].startswith('CMU3DMapIceSlabTray') and instance['matchKind'] == 'exact':
                from ice_tray_placement import align_tray
                align_tray(instance, transforms)
            sprite_poses['modeledFrameZero' if applied else instance['unsupportedState']] += 1
        if (model := library.get(instance.get('modelId'))) and model.get('hunterWindowStates'):
            from hunter_safety_glass import saved_pose as saved_window
            saved_window(instance, model, (defaults or {}).get(prototype_id, {}), record['components'], record.get('missingComponents', ()))
        if (model := library.get(instance.get('modelId'))) and model.get('barricadeDamageStates'):
            from barricade_states import saved_pose
            pose = saved_pose(model, (defaults or {}).get(prototype_id, {}), record['components'])
            if pose is None:
                instance.update(baseModelId=model['id'], modelId=None, matchKind='unmapped',
                                unsupportedState='Barricade saved appearance requires a reviewed state composition')
            else:
                instance['barricadeDamageState'] = pose
        if prototype_id in hunter_pipes and instance.get('modelId'):
            # PipeColorVisualizer replaces the mapper tint when AtmosPipeColor starts.
            model = library[instance['modelId']]
            source = (defaults or {}).get(prototype_id, {})
            sprite = source.get('Sprite', {})
            facing = ('South','North','East','West','SouthEast','SouthWest','NorthEast','NorthWest')
            if (record.get('missingComponents') or set(record['components']) - {'Transform'} or
                    not {'PipeColorVisuals','AtmosPipeColor','Appearance'} <= source.keys() or
                    source['AtmosPipeColor'].get('color', '#FFFFFF') != '#FFFFFF' or
                    not sprite.get('enableOverrideDir') or not sprite.get('noRot') or
                    sprite.get('overrideDir') != facing[model['referenceDirection']] or
                    sprite.get('sprite') != model['referenceRsi'] or
                    sprite.get('layers') != [dict(state=model['referenceState'], color='#6b675e',
                                                  map=['enum.PipeVisualLayers.Pipe'])]):
                subfloor_unknown[uid] = 'Hunter pipe needs original fixed direction and startup paint'
        if uid in subfloor_unknown:
            instance.update(baseModelId=instance.get('modelId'), modelId=None, modelStatus=None,
                matchKind='unmapped', unsupportedState='Subfloor visibility: ' + subfloor_unknown[uid])
        state_overrides = sorted(set(record["componentTypes"]) & STATE_COMPONENTS)
        if state_overrides:
            instance["stateOverrideComponents"] = state_overrides
            unapplied = [name for name in state_overrides if not ((name == 'Door' and door_applied) or
                         # CMU14 - saved_threshold_state verified the original base layer and count.
                         (name == 'Stack' and instance.get('matchKind') == 'exact' and
                          instance.get('modelId') == 'CMU3DHandful' + prototype_id and
                          'spriteState' in instance) or
                         # CMU14 - saved_pose checks both tactical lantern switches.
                         (name == 'HandheldLight' and instance.get('modelId') == 'CMU3DMapTacticalLantern' and
                          instance.get('spriteState') in ('lantern', 'lantern-on')) or
                         (name == 'Foldable' and fold_applied) or (name == 'RandomSprite' and random_applied) or
                         (name == 'Storage' and (instance.get('modelId') or '').startswith('CMU3DMapPocket')
                          and 'spriteState' in instance) or
                         (name == 'ItemToggle' and instance.get('modelId') in
                            ('CMU3DMapRMCLighter','CMU3DMapRMCZippo','CMU3DMapRMCZippoGold') and 'spriteState' in instance) or
                         (name == 'EntityStorage' and instance.get('modelId') in
                          ('CMU3DMapStasisBagOpen', 'CMU3DInteriorCMStasisBag', 'CMU3DInteriorCMStasisBagFolded',
                           'CMU3DMapBodyBag', 'CMU3DMapBodyBagFolded', 'CMU3DMapBodyBagOpen', 'CMU3DMapThermalTarpFolded')) or
                         (name == 'EntityStorage' and instance.get('modelId') in STORAGE_CASE_MODELS and
                          instance.get('spriteState') in ('open', 'closed', 'locked', 'unlocked', 'mining_open', 'sarcophagus0', 'sarcophagus1')))]
            instance['unappliedStateComponents'] = unapplied
            state_counts.update(unapplied)
        if override:
            sprite_overrides += 1
            instance["spriteOverride"] = {key: value for key, value in override.items() if key != "type"}
        high_ground = {**(defaults or {}).get(prototype_id, {}).get('CMUZLevelHighGround', {}),
                       **record['components'].get('CMUZLevelHighGround', {})}
        if (high_ground.get('stick') and not high_ground.get('supportOnlyFromAbove') and
                'CMUZLevelHighGround' not in record.get('missingComponents', ()) and
                len(high_ground.get('heightCurve', [])) > 1 and
                max(high_ground['heightCurve']) - min(high_ground['heightCurve']) > .01):
            if (grid_yaw := transforms.anchored_unit_grid_yaw(uid)) is not None:
                source_sprite = {**(defaults or {}).get(prototype_id, {}).get('Sprite', {}), **(override or {})}
                instance['zStair'] = {**high_ground, 'gridYaw': grid_yaw, 'sourceSprite': source_sprite}
        # CMU14 - only source atmosphere instances carry preview timing.
        if fog_fields and instance.get("outdoorPresentation") == "source atmosphere":
            instance.update(fog_fields)
        # CMU14 - retain the marker identity and distinguish runtime choices from saved art.
        # CMU14 - apply fog preview settings.
        if (record.get("fogMarker") and instance.get("matchKind") == "exact" and
                instance.get("outdoorPresentation") == "source atmosphere"):
            instance.update(matchKind="scenery-preview", sceneryPreviewSeed=scenery_preview[0],
                            fogMarker=record["fogMarker"], fogLifetimeSeconds=900, randomSpriteState="smoke")
            random_poses["seededPreview"] += 1
        # CMU14 - a table child already passed the RandomSprite preview state check.
        if record.get("treeMarker") == "RandomFloraTree" and instance.get("matchKind") == "scenery-preview":
            instance.update(treeMarker=record["treeMarker"], treeOffset=record["treeOffset"])
        if record.get("treeMarker") and instance.get("matchKind") == "exact":
            instance.update(matchKind="scenery-preview", sceneryPreviewSeed=scenery_preview[0],
                            treeMarker=record["treeMarker"], treeOffset=record["treeOffset"],
                            randomSpriteState=library[instance["modelId"]]["referenceState"])
            random_poses["seededPreview"] += 1
        # CMU14 - preserve the saved marker and component index for every generated plant.
        if record.get("potMarker") and instance.get("matchKind") == "exact":
            from planet_pot_preview import FIELDS
            instance.update({k: record[k] for k in FIELDS})
            instance.update(matchKind="scenery-preview", sceneryPreviewSeed=scenery_preview[0],
                            randomSpriteState=library[instance["modelId"]]["referenceState"])
            random_poses["seededPreview"] += 1
        instances.append(instance)
        referenced_prototypes.add(prototype_id)
    if 'CMU3DShipSupplyBankSouth' in library:
        from ship_storage_placement import group_cases
        group_cases(instances,records,defaults or {})
    tile_definitions = {entry["id"]: entry for entry in inventory.get("tiles", [])}
    palette = {}
    tile_aliases = inventory.get("mapTileMigrations", {})
    for key, saved_id in header.get("tilemap", {}).items():
        tile_id = tile_aliases.get(saved_id, saved_id)
        info = tile_definitions.get(tile_id, {})
        entry = {field: info.get(field) for field in ("sprite", "variants", "edgeSprites", "edgeSpritePriority", "allowRotationMirror")}
        entry["prototype"] = tile_id
        if saved_id != tile_id:
            entry["savedPrototype"] = saved_id
        palette[str(key)] = entry
    tiles = []
    tile_errors = []
    tile_chunk_count = 0
    edge_materials = {}
    from planet_tile_edges import assign_material, tiles_with_edges
    for uid, record in sorted(records.items()):
        grid = record["components"].get("MapGrid")
        if not grid:
            continue
        try:
            gx, gy, yaw, map_root = transforms.resolve(uid)
            if map_root not in map_roots:
                raise TransformError("Grid is not attached to an exported map")
        except TransformError as error:
            tile_errors.append({"grid": uid, "error": str(error)})
            continue
        cosine, sine = math.cos(yaw), math.sin(yaw)
        tile_size = float(grid.get("tileSize", 1))
        if tile_size != 1:
            tile_errors.append({"grid": uid, "error": "Non-unit grid tiles are unsupported"})
            continue
        def grid_tiles():
            nonlocal tile_chunk_count
            for chunk_id, chunk in (grid.get("chunks", {}) or {}).items():
                tile_chunk_count += 1
                try:
                    decoded = decode_chunk(chunk)
                except (ValueError, KeyError, TypeError) as error:
                    tile_errors.append({"grid": uid, "chunk": str(chunk_id), "error": str(error)})
                    continue
                yield from decoded
        for tile in tiles_with_edges(grid_tiles(), palette, int(grid.get("chunkSize",16))):
            tile_id = str(tile["palette"])
            if tile_id not in palette:
                tile_errors.append({"grid": uid, "cell": [tile["x"],tile["y"]], "error": "Unknown palette ID " + tile_id})
                continue
            definition = tile_definitions.get(palette[tile_id]["prototype"])
            if not tile.get("edgeLayers") and (palette[tile_id]["prototype"] == "Space" or definition is not None and not definition.get("sprite")):
                continue
            x = gx + cosine * tile["x"] - sine * tile["y"]
            y = gy + sine * tile["x"] + cosine * tile["y"]
            # Region selection tests the tile center; output retains its corner.
            if not in_region(x + .5 * (cosine - sine), y + .5 * (sine + cosine), region):
                continue
            assign_material(tile,palette,edge_materials)
            tiles.append({**tile, "x": round(x, 6), "y": round(y, 6), "z": level,
                          "yaw": round(yaw, 9), "grid": uid})
    points = [(instance["position"][0], instance["position"][1]) for instance in instances]
    for tile in tiles:
        cosine, sine = math.cos(tile["yaw"]), math.sin(tile["yaw"])
        points.extend((tile["x"] + cosine * x - sine * y, tile["y"] + sine * x + cosine * y)
                      for x, y in ((0, 0), (0, 1), (1, 0), (1, 1)))
    bounds = ([min(point[0] for point in points), min(point[1] for point in points),
               max(point[0] for point in points), max(point[1] for point in points)] if points else [0, 0, 0, 0])
    from hunter_rack_placement import fit_bay_glass, fit_power_arrows, fit_rack_feet, fit_plinth_corner, resolve_screen_mounts, resolve_transformer_mounts
    resolve_transformer_mounts(instances, records)
    fit_bay_glass(instances, records, library)
    fit_power_arrows(instances, records, library)
    fit_rack_feet(instances, records, library)
    fit_plinth_corner(instances, records, library)
    resolve_screen_mounts(instances, records, library)
    video_panels=[e for e in instances if e.get('modelId')=='CMU3DShipVideoBankEast']
    if video_panels:
        from hunter_rack_placement import hull_locations
        ribs=hull_locations(instances,records,{'RMCWallHybrisaReinforced'})
        for e in video_panels:
            if (records[e['id']]['components']['Transform'].get('parent'),*e['position']) in ribs:
                angle=e['yaw']-math.pi/2
                e['materialOffset']=[.102*math.sin(angle),-.102*math.cos(angle)]
    from barge_landings import select as select_barge_landings
    select_barge_landings(instances, records, transforms, library)
    from planet_outdoor_appearance import resolve_strata_pairs
    resolve_strata_pairs(instances, transforms, library)
    from planet_ruin_contacts import fit_ruins
    fit_ruins(instances, records, defaults or {}, library, hidden, normalize_tint)
    geometry_variants, layout_stats = resolve_layout(instances, models, records, defaults or {}, transforms,
                                                    excluded_terrain_sources=hidden)
    from sprite_states import scene_variants
    if gas_network is not None:
        from gas_pipe_network import rank_crossings
        rank_crossings(instances,records,defaults or {},transforms,library)
    from ground_remains_placement import select_stone_ash, select_wall_parasite
    select_stone_ash(instances, library, records, defaults or {})
    select_wall_parasite(instances, library, records, defaults or {})
    from vase_placement import select_flower_contacts
    select_flower_contacts(instances, library, records, defaults or {})
    scene_variants(instances, library, geometry_variants)
    from wheelchair_placement import assemble as assemble_wheelchairs
    assemble_wheelchairs(instances,library,geometry_variants,records,defaults or {})
    # CMU14 - keep all eight bands synchronized with the status layer.
    from vent_unit_states import assemble as assemble_ventunits
    assemble_ventunits(instances, library, geometry_variants)
    # CMU14 - fit the animated paper to its exposed wall face.
    from silicon_mounts import assemble as assemble_silicons
    assemble_silicons(instances, library, geometry_variants, records, defaults or {}, transforms)
    # CMU14 - combine matching directional van panels for the saved frame.
    from street_fleet_states import assemble as assemble_streetfleet
    assemble_streetfleet(instances, library, geometry_variants)
    # CMU14 - use the closed storage appearance from the map.
    # CMU14 - assemble the three source sections of a freestanding dispenser.
    # CMU14 - resolve drink dispensers and their local countertop clearance.
    from author_map_bartaps import assemble as assemble_bar_taps
    assemble_bar_taps(instances, library, geometry_variants, records)
    from author_map_deckstands import assemble as assemble_deck_stands
    assemble_deck_stands(instances, library, geometry_variants)
    from alley_bin_states import assemble as assemble_alleybins
    assemble_alleybins(instances, library, geometry_variants)
    from music_box_states import assemble as assemble_jukeboxes
    assemble_jukeboxes(instances,library,geometry_variants)
    if gas_network is not None:
        from binary_pump_states import fit_crossings
        fit_crossings(instances, transforms, geometry_variants)
    for entity in instances:
        if entity.get('metalWire'):
            model=library[entity['modelId']]
            key=model['id']+':metal_wire'
            geometry_variants.setdefault(key,model['parts']+model['foldingBarricadeLayers']['metal_wire']['frames'][0]['parts'])
            entity['geometryKey']=key
    from reagent_tank_states import scene_variants as tank_variants
    tank_variants(instances, library, geometry_variants)
    from charger_states import scene_variants as charger_variants
    charger_variants(instances, library, geometry_variants)
    # CMU14 - share the source pose between the viewer and both scene exports.
    from xeno_states import RESIN_DOOR, RESIN_RSI, resin_key
    for entity in instances:
        if entity.get('modelId') == RESIN_DOOR and 'resinFrame' in entity:
            state = entity['referenceState']
            entity['geometryKey'] = resin_key(state)
            geometry_variants[entity['geometryKey']] = library[RESIN_DOOR]['xenoStates'][RESIN_RSI][state]['frames'][0]['parts']
    from layered_airlocks import saved_parts as saved_airlock_parts
    for entity in instances:
        model = library.get(entity.get('modelId'))
        if not model or not model.get('airlockLayers'):
            continue
        parts = saved_airlock_parts(entity, model, (defaults or {}).get(entity['prototype'], {}), records[entity['id']]['components'])
        if not parts:
            entity.update(baseModelId=model['id'], modelId=None, matchKind='unmapped', unsupportedState='Airlock requires live layer state')
        else:
            key = f"{model['id']}:layers:" + ','.join(
                f"{p['label']}@{p['min'][0]:.4f},{p['min'][1]:.4f},{int(p.get('unshaded',False))}"
                for p in parts)
            geometry_variants[key] = parts
            entity.update(geometryKey=key, airlockLayersResolved=True)
    from solution_glass_states import scene_variants as solution_variants
    solution_variants(instances, library, geometry_variants)
    from planet_disposal_contact import fit_disposal
    fit_disposal(instances, library, records, geometry_variants)
    from planet_pot_offsets import fit_pots
    fit_pots(instances, library, records, geometry_variants)
    from foam_wall_states import apply_scene as foam_variants
    foam_stats = foam_variants(instances, library, records, defaults or {}, transforms, geometry_variants, normalize_tint)
    from planet_factory_belt import order_belts
    order_belts(instances, library, records, geometry_variants)
    from planet_floor_rugs import order_mats, support_edges
    order_mats(instances, library)
    from planet_deck_grates import fit_grates
    fit_grates(instances, library, records, geometry_variants)
    from crate_lid_placement import fit_medical_crates, fit_steel_crates
    fit_steel_crates(instances, library, geometry_variants, records)
    fit_medical_crates(instances, library, geometry_variants, records)
    placement_stats = resolve_placements(instances, models, geometry_variants, records=records)
    # CMU14 - account for the height of the elevator grating.
    from vent_unit_states import seat as seat_vent_units
    seat_vent_units(instances, records)
    from reclaimer_placement import seat_intake
    seat_intake(instances, records)
    from work_pileups import assemble as assemble_pileups
    assemble_pileups(instances,library,geometry_variants,records,defaults or {})
    from field_tents import assemble_tents
    assemble_tents(instances,library,geometry_variants,records,defaults or {},camouflage)
    from blue_loader import fit_blue_loaders
    fit_blue_loaders(instances, library, geometry_variants, records, defaults or {})
    from loader_wrecks import fit_wrecks
    fit_wrecks(instances, library, geometry_variants, records, defaults or {})
    from planet_stone_seating import fit_stone_edges
    fit_stone_edges(instances, library, records)
    if gas_network is not None:
        from gas_pipe_network import place_risers
        place_risers(instances, records, library, geometry_variants)
    support_edges(instances, library, placement_stats)
    from cryo_window_placement import apply as fit_cryo_windows
    fit_cryo_windows(instances, library, records, geometry_variants)
    from shuttle_frame_placement import apply as fit_shuttle_frame
    fit_shuttle_frame(instances, records, geometry_variants)
    from reagent_tank_placement import cabinet, resolve as place_cladding
    if any(cabinet(model) for model in models):
        placement_stats['shopCabinetsOnFloorCladding'] = place_cladding(instances, library, geometry_variants,
                                                                      cabinet_sources=(records,defaults or {}))
    if any(e.get("modelId")=="CMU3DMapWardrobeMining" for e in instances):
        place_cladding(instances, library, geometry_variants, cabinet_sources=(records,defaults or {}), mining_closets=True)
    # CMU14 - preserve saved fixture clearances.
    from wooden_cabinet_states import seat_steel_lockers
    seat_steel_lockers(instances, records, library)
    from shop_cabinet_placement import apply as place_shop_cabinets
    place_shop_cabinets(instances, library, geometry_variants, records)
    from crate_lid_placement import resolve as place_crate_items
    lid_contacts = place_crate_items(instances, library, geometry_variants, records, defaults or {})
    if lid_contacts:
        placement_stats['closedCrateLidContacts'] = lid_contacts
    from sheet_pile_placement import apply as place_sheet_piles
    place_sheet_piles(instances, library, geometry_variants, records, defaults or {})
    # CMU14 - align the edge with the fixed platform corner, independently of movable props.
    if "CMU3DSandbagBarricade" in library:
        corners = [part for part in instances if part.get("prototype") in ("CMPlatform", "RMCPlatformStrata")]
        if corners:
            for item in instances:
                if item.get("modelId") != "CMU3DSandbagBarricade":
                    continue
                parent = transforms.local(item["id"]).get("parent")
                dx, dy = math.sin(item["yaw"]), -math.cos(item["yaw"])
                corner = item["position"][0] + dx, item["position"][1] + dy
                edges = {part["prototype"] for part in corners
                         if math.dist(corner, part["position"][:2]) <= .01 and
                         transforms.local(part["id"]).get("parent") == parent}
                if len(edges) == 2:
                    x, y, z = item.get("renderOffset", [0, 0, 0])
                    item["renderOffset"] = [x + .5 * dx, y + .5 * dy, z]
    from cut_flower_placement import apply as place_cut_flowers
    place_cut_flowers(instances, library, records, defaults or {})
    from ground_remains_placement import apply as place_ground_remains
    place_ground_remains(instances, library, records, defaults or {})
    # CMU14 - fit the saved transparent effect to the rendered treads on its own grid.
    stepped = "CMU3DPlanetPerspectiveDarknessStairs"
    if stepped in library:
        def shade_cell(item):
            return transforms.local(item["id"]).get("parent"), tuple(item["position"])

        stairs = {shade_cell(item):item for item in instances
                  if item.get("modelId")=="CMU3DInheritedStructureRMCAlmayerStairsCloud"}
        for item in instances:
            if item.get("modelId")=="CMU3DPlanetPerspectiveDarkness" and (support:=stairs.get(shade_cell(item))):
                item.update(modelId=stepped, renderYaw=support["renderYaw"])
    from vase_placement import apply as place_flower_vases
    place_flower_vases(instances, library, records)
    from statue_placement import apply as place_statues
    place_statues(instances, library, records)
    from architecture_rail_order import apply_rail_order
    apply_rail_order(instances, records)
    from slab_openings import apply_scene as apply_slab_openings
    slab_stats = apply_slab_openings(instances, tiles, library, records, defaults or {}, transforms, geometry_variants,
                                   tilemap=header.get("tilemap", {}))
    from elevation import apply_scene as apply_elevation
    # CMU14 prior: from planet_grid_decals import indexed_decals
    from planet_decal_preview import decal_groups
    # CMU14 prior: from planet_grid_decals import appearance as decal_appearance
    from planet_grid_decals import appearance as decal_appearance, decal_intersects
    definitions = inventory.get("decalDefinitions", {})
    decal_art = {}
    used_decal_art = {}
    decal_uid = 0
    # CMU14 prior: for owner, record in records.items():
    # CMU14 prior: components = record["components"]
    # CMU14 prior: if "DecalGrid" not in components and "DecalChunk" not in components:
    # CMU14 prior: continue
    # CMU14 prior: grid = components.get("ChunkEntity", {}).get("root", transforms.local(owner).get("parent")) if "DecalChunk" in components else owner
    for grid, entries, marker in decal_groups(records, transforms, hidden, palette, scenery_preview):
        if grid not in records or grid in hidden:
            continue
        gx, gy, grid_yaw, root = transforms.resolve(grid)
        if root not in map_roots:
            continue
        cosine, sine = math.cos(grid_yaw), math.sin(grid_yaw)
        # CMU14 prior: for data, pos, index, saved_id in indexed_decals(components):
        for data, pos, index, saved_id in entries:
            decal_id = str(data["id"])
            model_id = "CMU3DPlanetDecal" + decal_id
            decal_uid -= 1
            if decal_id in definitions and decal_id not in decal_art:
                decal_art[decal_id] = decal_appearance(ROOT, definitions[decal_id])
            art = decal_art.get(decal_id)
            if not art and model_id not in library:
                reason = ("absent_decal_prototype" if "decalDefinitions" in inventory and decal_id not in definitions
                          else "missing_decal_source")
                exclusions[reason] += 1
                continue
            dx, dy = finite_vector(pos)
            width, height = art["size"] if art else (32,32)
            dx, dy = dx+width/64, dy+height/64
            x = gx + cosine * dx - sine * dy
            y = gy + sine * dx + cosine * dy
            tint = normalize_tint(data.get("color") or "#FFFFFF")
            # CMU14 prior: if not in_region(x, y, region) or (len(tint) == 9 and tint.endswith("00")):
            if len(tint) == 9 and tint.endswith("00"):
                continue
            if not in_region(x, y, region) and not (art and decal_intersects(
                    x, y, art["size"], grid_yaw+radians(data.get("angle", 0)), region, art["snapCardinals"])):
                continue
            if limit and len(instances) >= limit:
                exclusions["instance_limit"] += 1
                continue
            if art:
                model_id = "decal:" + decal_id
                used_decal_art[model_id] = art
            instances.append(dict(id=decal_uid, prototype=decal_id, position=[round(x,6),round(y,6),level],
                yaw=grid_yaw+radians(data.get("angle",0)), decalGridYaw=grid_yaw if not art or art["snapCardinals"] else None, decalGrid=grid, decalTint=tint,
                decalIndex=index,savedDecalId=saved_id,decalCoordinates=list(finite_vector(pos)),decalOwnerYaw=grid_yaw,
                decalZIndex=int(data.get("zIndex",0)), modelId=model_id, modelStatus=library.get(model_id,{}).get("status","source decal"),
                matchKind="exact", matchedPrototype=decal_id, outdoorPresentation="saved grid decal"))
            # CMU14 - preview generated layers separately from the grid's saved IDs.
            if marker is not None:
                prototype, marker_uid, seed = marker
                # CMU14 - report the selected artwork in the preview panel.
                sprite = definitions[decal_id]["sprite"]
                state = sprite.get("state") if isinstance(sprite, dict) else None
                instances[-1].update(matchKind="scenery-preview", sceneryPreviewSeed=seed,
                    randomSpriteState=state or decal_id,
                    decalMarker=prototype, decalMarkerUid=marker_uid, decalAttempt=data["attempt"],
                    outdoorPresentation="seeded grid decal")
    elevation_stats = apply_elevation(instances, tiles, records, transforms, library, geometry_variants)
    from prefab_fitting_placement import apply as place_prefab_fittings
    place_prefab_fittings(instances, library, geometry_variants, records)
    from display_target_placement import apply as place_display_targets
    place_display_targets(instances, library, geometry_variants, records)
    from mohawk_seat_placement import apply as place_mohawk_seats
    place_mohawk_seats(instances, library, geometry_variants, records)
    from empty_utility_mount import share_vent_grilles
    share_vent_grilles(instances, geometry_variants, records)
    from mohawk_cabin_recesses import apply as recess_mohawk_hulls
    recess_mohawk_hulls(instances,library,geometry_variants,records)
    from field_tents import clear_ladders
    clear_ladders(instances,records)
    from work_pileups import clear_scrap
    clear_scrap(instances,records)
    from field_tent_contacts import fit_tent_sites
    fit_tent_sites(instances,records,library,geometry_variants)
    from cargo_pads import support_freight
    support_freight(instances,records)
    from planet_wall_stain_projection import project as project_wall_stains
    project_wall_stains(instances, library, geometry_variants, defaults or {}, records, used_decal_art)
    from planet_hunter_glow_projection import project as project_hunter_glows
    project_hunter_glows(instances, library, geometry_variants, defaults or {})
    from planet_cave_board_contacts import project_litter
    project_litter(instances, library, geometry_variants)
    from planet_rock_joints import fit_edges
    fit_edges(instances, library, records, geometry_variants)
    from planet_concrete_contacts import fit_planters
    fit_planters(instances, library, records, geometry_variants)
    # CMU14 - clear the shared counter track after support selection.
    from register_placement import fit_registers
    fit_registers(instances)
    # CMU14 - fit the plant stack on its selected support after elevation.
    if scenery_preview is not None:
        from planet_pot_preview import fit
        fit(instances, library, records)
    result = {"schemaVersion": 1, "modelsUrl": "../generated/models.json",
            "coordinates": {"axes": "X/Y horizontal; Z up", "unit": "one game tile", "yaw": "radians, counterclockwise about +Z",
                            "tileOrigin": "x/y is the world position of the lower-left tile corner before yaw rotation; "
                                          "center adds rotate(yaw, [0.5,0.5])", "z": "selected map level index; not physical floor height"},
            "map": {"level": level, "bounds": [round(value, 6) for value in bounds],
                    "defaultFocus": choose_focus(instances, bounds, level), "levels": [{"z": level, "label": f"Level {level}"}]},
            "instances": instances, "sourceDecals":used_decal_art, "tiles": tiles, "tilePalette": palette, "geometryVariants": viewer_geometry_variants(geometry_variants),
            "sourceReferences": {prototype_id: source_reference(prototypes[prototype_id], inventory.get("resources", {}))
                                 for prototype_id in sorted(referenced_prototypes)},
            # CMU14 - match the source appearance and saved marker selection.
            # CMU14 prior: "diagnostics": {**placement_stats, "elevation": elevation_stats, "foamAppearance": foam_stats, "slabOpenings": slab_stats, "layout": layout_stats, "doorPoses": dict(door_poses), "foldPoses": dict(fold_poses), "randomSpritePoses": dict(random_poses), "savedEntityCount": len(records), "metadataEntityCount": header.get("meta", {}).get("entityCount"),
            "diagnostics": {**placement_stats, "elevation": elevation_stats, "foamAppearance": foam_stats, "slabOpenings": slab_stats, "layout": layout_stats, "doorPoses": dict(door_poses), "foldPoses": dict(fold_poses), "randomSpritePoses": dict(random_poses), "savedEntityCount": saved_count, "metadataEntityCount": header.get("meta", {}).get("entityCount"),
                            "exportedInstances": len(instances), "exportedTiles": len(tiles), "tileChunksRead": tile_chunk_count,
                            "excluded": dict(sorted(exclusions.items())), "transformErrors": errors, "tileErrors": tile_errors,
                            "spriteOverrideCount": sprite_overrides, "unappliedStateComponentCounts": dict(sorted(state_counts.items())),
                            "spriteStatePoses": dict(sprite_poses),
                            "sourceSubfloorHidden": subfloor_hidden, "sourceDisposalExposed": disposal_exposed,
                            "region": region, "instanceLimit": limit,
                            "limitations": ["Offline saved-map state only; no live simulation, visibility or runtime-spawned entities.",
                                            "Draft and inherited model mappings are review candidates, not approved faithful replacements.",
                                            "Explicit stable door and fold poses select linked models. Animation, occupancy, power and damage remain unsupported.",
                                            "Explicit single-layer RandomSprite mappings require a saved selection and white/default color; unknown selections remain markers.",
                                            "Explicit generic RSI state models select frame zero for a proven saved/default appearance; unsupported appearances remain sprite fallbacks. Other sprite overrides are exposed as reference data.",
                                            "Reagent tank geometry uses serialized/default four-layer sprite snapshots before the live solution visualizer; saved appearance data requiring that owner remains unresolved.",
                                             "Selected panels and authored floor corners follow source neighbour keys; other corner families, decals, lighting and edge overlays remain incomplete.",
                                            "Non-unit grid tiles and malformed/unresolved transforms are reported and omitted."]}}
    from multiz import project_stairs
    project_stairs(result)
    from planet_glow_lighting import light_floor_tiles, project_canopies
    light_floor_tiles(tiles, palette, records, defaults or {}, transforms, hidden, map_roots,
                     # CMU14 - include incident plant light on saved grid decals.
                     # CMU14 prior: ROOT / "Resources/Textures/_RMC14/Effects/LightMasks/quad_cone.png", instances, library)
                     ROOT / "Resources/Textures/_RMC14/Effects/LightMasks/quad_cone.png", instances, library, used_decal_art, ROOT)
    project_canopies(instances, result["geometryVariants"])
    from planet_vine_walls import fit_vines
    fit_vines(instances, library, records, result["geometryVariants"])
    from planet_mining_tracks import order_tracks
    order_tracks(instances, records)
    from planet_shep import fit_rows
    fit_rows(instances, library, records, result["geometryVariants"])
    from planet_charon_walkway_support import fit_walkways
    fit_walkways(instances, records)
    from joe_storage_placement import share_bays
    share_bays(instances, records)
    from planet_charon_grass import fit_grass
    fit_grass(instances, library, records, result["geometryVariants"])
    result["diagnostics"]["matchCounts"] = dict(sorted(Counter(instance["matchKind"] for instance in instances).items()))
    return result


def apply_round_start_storage(path, relative, records, capture):
    """Apply observed entity_storage membership to the in-memory copy of this save."""
    sample = capture["maps"].get(relative)
    if sample is None:
        raise ValueError(f"No round-start storage capture for {relative}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != sample["sha256"]:
        raise ValueError(f"Map differs from its round-start storage capture: {relative}")

    released = sample["released"]
    observed_ids = [row["clientUid"] for row in released if "clientUid" in row]
    if any(type(uid) is not int or uid <= 0 for uid in observed_ids) or len(set(observed_ids)) != len(observed_ids):
        raise ValueError(f"Invalid released client entity IDs in {relative}")
    for action in ("released", "stored"):
        for row in sample[action]:
            item = records.get(row["uid"])
            host = records.get(row["host"])
            if (item is None or item["prototype"] != row["prototype"] or
                    host is None or host["prototype"] != row["hostPrototype"]):
                raise ValueError(f"Storage capture owner mismatch in {relative}: {row}")
            containers = host["components"].setdefault("ContainerContainer", {}).setdefault("containers", {})
            storage = containers.setdefault("entity_storage", {"showEnts": False, "ents": []})
            members = storage.setdefault("ents", [])
            if storage.get("showEnts") or (row["uid"] in members) != (action == "released"):
                raise ValueError(f"Unexpected saved storage membership in {relative}: {row}")
            if action == "stored":
                members.append(row["uid"])
                # A newly stored item witnesses a successful close. RMCStorageSystem
                # restores the prior lock after EntityStorageCloseOnMapInit.
                if (host["prototype"] == "RMCLockerResearchDirector" and
                        "EntityStorageCloseOnMapInit" not in (host.get("missingComponents") or ()) and
                        host["components"].get("EntityStorage", {}).get("open") is True):
                    host["components"]["EntityStorage"]["open"] = False
                continue
            members.remove(row["uid"])
            if "clientUid" in row:
                item["observedClientUid"] = row["clientUid"]
            item["components"].pop("InsideEntityStorage", None)
            item["components"]["Transform"].update(parent=host["components"]["Transform"]["parent"],
                                                    pos=row["position"], rot=f"{row['rotation']}rad")
    transforms = WorldTransforms(records)
    for row in released:
        if math.dist(transforms.resolve(row["uid"])[:2], row["world"]) > .001:
            raise ValueError(f"Released item transform differs from the connected client in {relative}: {row}")


class SceneBuilder:
    """Load the shared source data once for one or more saved map scenes."""

    def __init__(self, root: Path, inventory: dict, model_path: Path, *, scenery_seed: int | None = None,
                 # CMU14 - apply fog preview settings.
                 # CMU14 prior: round_start_storage: Path | None = None):
                 round_start_storage: Path | None = None,
                 fog_preset: str | None = None, fog_seconds: float = 0.):
        from planet_grid_decals import source_definitions
        from solution_glass_states import configure_source

        self.root = root
        self.scenery_seed = scenery_seed
        self.storage_capture = None
        if round_start_storage is not None:
            self.storage_capture = json.loads(round_start_storage.read_bytes())
            if self.storage_capture.get("schemaVersion") != 1:
                raise ValueError(f"Unsupported round-start storage capture: {round_start_storage}")
        self.inventory = inventory
        self.paths = {entry["path"] for entry in inventory["maps"]}
        kinds, self.load_issues, _ = art_inventory.load_prototypes(root, include_art=False)
        self.game_maps = kinds["gameMap"]
        # CMU14 - preset IDs follow DestroyOnPresetSystem's exact comparison.
        if fog_preset is not None and fog_preset not in kinds.get("gamePreset", {}):
            raise ValueError(f"Unknown fog preview preset {fog_preset!r}")
        self.fog_preset = fog_preset
        self.fog_seconds = fog_seconds
        self.resolver = art_inventory.Resolver(kinds["entity"])
        self.planet_camouflages = planet_camouflages(kinds, self.resolver)
        configure_source(kinds)
        # CMU14 - validate the source table before resolving the Sorokyne tree marker.
        self.tree_table = kinds.get("entityTable", {}).get("FloraTreeTable", {}).get("table")
        # Inventories select the maps. Current prototype definitions supply their artwork,
        # including numbered crayon decals absent from older inventories.
        inventory["decalDefinitions"] = source_definitions(kinds)
        tile_resolver = art_inventory.Resolver(kinds["tile"])
        for tile in inventory.get("tiles", []):
            if "edgeSpritePriority" not in tile and tile["id"] in kinds["tile"]:
                tile["edgeSpritePriority"] = tile_resolver.resolve(tile["id"]).get("edgeSpritePriority", 0)
        self.model_files = []
        files = [model_path] if model_path.is_file() else sorted(model_path.rglob("*.yml"))
        for path in files:
            entries = art_inventory.load_yaml(path.read_text(encoding="utf-8")) or []
            self.model_files.append((path, [entry for entry in entries if entry.get("type") == "cmu3DModel"]))
        self.models = [model for _, entries in self.model_files for model in entries]

    def level(self, path: Path, variant: str, name: str, level: int, region, limit: int) -> dict:
        relative = path.relative_to(self.root).as_posix()
        if relative not in self.paths:
            raise ValueError(f"Map missing from inventory. Regenerate it with inventory.py --map {variant}")
        print(f"Reading {relative}...", flush=True)
        header, records = read_map(path, self.inventory.get("mapPrototypeMigrations"))
        if self.storage_capture is not None:
            apply_round_start_storage(path, relative, records, self.storage_capture)
        defaults, errors = {}, []
        for prototype_id in sorted({record["prototype"] for record in records.values()} - {""}):
            try:
                defaults[prototype_id] = art_inventory.component_map(self.resolver.resolve(prototype_id))
            except art_inventory.ResolutionError as error:
                errors.append({"prototype": prototype_id, "error": str(error)})
        # CMU14 - a marker-only inventory does not list the animated plant separately.
        if self.scenery_seed is not None and {"CMPottedPlantRandom", "PottedPlantRandom"}.intersection(defaults):
            defaults["PottedPlant26"] = art_inventory.component_map(self.resolver.resolve("PottedPlant26"))
        resource_path = '/Maps/' + relative.partition('/Maps/')[2]
        # CMU14 - the timed wall may be absent from the saved catalogue.
        if self.scenery_seed is not None and "RMCFogSpawner15" in defaults:
            defaults["RMCFogWall15"] = art_inventory.component_map(self.resolver.resolve("RMCFogWall15"))
        # CMU14 - resolve RandomSprite pools absent from a marker-only map.
        if self.scenery_seed is not None and "RandomFloraTree" in defaults:
            from planet_tree_preview import configure_table
            configure_table(defaults, self.tree_table,
                            lambda child: art_inventory.component_map(self.resolver.resolve(child)))
        data = build_scene(header, records, self.inventory, self.models, defaults, level=level,
                           region=region, limit=limit, camouflage=self.planet_camouflages.get(resource_path, 'Jungle'),
                           # CMU14 - apply fog preview settings.
                           fog_preset=self.fog_preset, fog_seconds=self.fog_seconds,
                           scenery_preview=(self.scenery_seed, relative) if self.scenery_seed is not None else None)
        del header, records, defaults
        data["map"].update(path=relative, variant=variant, name=name)
        data["map"]["levels"][0]["path"] = relative
        if self.storage_capture is not None:
            sample = self.storage_capture["maps"][relative]
            data["map"]["levels"][0]["roundStartStorage"] = {
                "stored": len(sample["stored"]), "released": len(sample["released"]), "mapSha256": sample["sha256"]}
        data["diagnostics"]["prototypeResolutionErrors"] = errors
        data["diagnostics"]["prototypeLoadIssues"] = self.load_issues
        enrich_materials(data, self.root)
        return data

    def scene(self, variant: str, definition: dict, *, level=0, all_levels=False, region=None, limit=0) -> dict:
        select_map(definition, level)
        levels = (range(-len(definition.get("mapsBelow", [])), len(definition.get("mapsAbove", [])) + 1)
                  if all_levels else [level])
        scenes = [self.level(configured_level(self.root, definition, deck), variant,
                             definition.get("mapName", variant), deck, region, limit) for deck in levels]
        if all_levels:
            from multiz import stack_scenes
            return stack_scenes(scenes, level, consume=True)
        return scenes[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--inventory", type=Path, default=ROOT / "Tools/three_d/generated/inventory.json")
    parser.add_argument("--models", type=Path, default=ROOT / "Content.CMU/Resources/ThreeD/Prototypes/World")
    parser.add_argument("--variant", default="classic", help="GameMap ID, /Maps/ resource path, classic, or redux")
    parser.add_argument("--level", type=int, default=0)
    parser.add_argument("--all-levels", action="store_true", help="Assemble every configured map at physical floor spacing")
    parser.add_argument("--round-start-storage", nargs="?", type=Path, const=DEFAULT_STORAGE_CAPTURE,
                        help="Replay the headless storage capture after map initialization.")
    parser.add_argument("--region", nargs=4, type=float, metavar=("MIN_X", "MIN_Y", "MAX_X", "MAX_Y"))
    parser.add_argument("--limit", type=int, default=0, help="Maximum visible entities; zero exports all")
    parser.add_argument("--output", type=Path, default=ROOT / "Tools/three_d/generated/scene.json")
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("--limit cannot be negative")
    if args.region and (not all(math.isfinite(value) for value in args.region) or
                        args.region[0] >= args.region[2] or args.region[1] >= args.region[3]):
        parser.error("--region must be finite and have MIN < MAX")
    root = args.root.resolve()
    inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
    builder = SceneBuilder(root, inventory, args.models, round_start_storage=args.round_start_storage)
    try:
        definition = art_inventory.map_sources(root, builder.game_maps, [args.variant], False)[args.variant]
        scene = builder.scene(args.variant, definition, level=args.level, all_levels=args.all_levels,
                              region=tuple(args.region) if args.region else None, limit=args.limit)
    except ValueError as error:
        parser.error(str(error))
    from scene_io import write_scene
    write_scene(scene, args.output)
    print(json.dumps({"map": scene["map"], "diagnostics": scene["diagnostics"]}, indent=2))


if __name__ == "__main__":
    main()
