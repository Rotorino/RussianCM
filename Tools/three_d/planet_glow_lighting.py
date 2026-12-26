"""Evaluate the RMCGlowshroom light at saved map-plane receiver points.

The reference implementations are RobustToolbox's Clyde/Shaders/shadow-depth
vertex and fragment shaders and Resources/Shaders/Internal/light-{hard,soft}
and light_shared. The light uses the existing _RMC14 ConeQuad texture.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image


@lru_cache(maxsize=1)
def mask_pixels(source: Path):
    with Image.open(source) as texture:
        red = np.asarray(texture.convert("RGB"), dtype=float)[:, :, 0] / 255
    return np.where(red <= .04045, red / 12.92, ((red + .055) / 1.055) ** 2.4)


@lru_cache(maxsize=256)
def shadow_moments(clockwise_edges):
    # Clyde renders one 512-texel polar depth row per shadow-casting light.
    bins = np.arange(512)
    angle = ((bins + .5) / 512 * 2 - 1) * np.pi
    ray_x, ray_y = -np.cos(angle), np.sin(angle)
    depth = np.full(512, 1234.)
    moment = depth ** 2
    for ax, ay, bx, by in clockwise_edges:
        dx, dy = bx - ax, by - ay
        if dx * ay - dy * ax > 0:
            continue
        denom = ray_x * dy - ray_y * dx
        with np.errstate(divide="ignore", invalid="ignore"):
            distance = (ax * dy - ay * dx) / denom
            along = (ax * ray_y - ay * ray_x) / denom
            slope = distance[bins ^ 1] - distance
        hit = (distance > 0) & (distance < depth) & (along >= 0) & (along <= 1)
        depth[hit] = distance[hit]
        moment[hit] = distance[hit] ** 2 + .25 * slope[hit] ** 2
    return depth, moment


def visibility(x, y, clockwise_edges, soft):
    distance = np.hypot(x, y)
    depth, moment = shadow_moments(clockwise_edges)

    def sample(offset_x, offset_y):
        col = (np.arctan2(offset_y, -offset_x) / np.pi + 1) * 256 - .5
        left = np.floor(col).astype(int)
        fraction = col - left
        def interpolate(row):
            return row[left % 512] * (1 - fraction) + row[(left + 1) % 512] * fraction
        mean = interpolate(depth)
        variance = np.maximum(interpolate(moment) - mean ** 2, 0)
        return mean, np.where(distance <= mean, 1, variance / (variance + (distance - mean) ** 2 + 1e-30))

    if not soft:
        _, chance = sample(x, y)
        t = np.clip((chance - .1) / .9, 0, 1)
        return t * t * (3 - 2 * t)

    step = 1.5 / (32 * np.maximum(distance, 1e-30))
    taps = (0, 1, -1, 2, -2, 3, -3)
    samples = [sample(x + i * y * step, y - i * x * step) for i in taps]
    nearest = np.maximum(.001, np.minimum.reduce([z for z, _ in samples]))
    sigma = np.maximum(.001, (distance - nearest) * .75)
    weights = [np.exp(-i ** 2 / (2 * sigma ** 2)) for i in taps]
    return sum(w * sample_result[1] for w, sample_result in zip(weights, samples)) / sum(weights)


def contribution(x, y, mask_file, clockwise_edges=(), *, soft=True):
    """Scalar before light RGB and surface albedo, with offsets in tiles from the light."""
    x, y = np.broadcast_arrays(np.asarray(x, dtype=float), np.asarray(y, dtype=float))
    mask = mask_pixels(mask_file)
    h, w = mask.shape
    u = np.clip(((.5 + x / 2.5) * w).astype(int), 0, w - 1)
    v = np.clip(((.5 - y / 2.5) * h).astype(int), 0, h - 1)
    s = np.minimum(np.sqrt(1 + x*x + y*y) / 1.25, 1)
    value = mask[v, u] * (1 - s*s) ** 2 / (1 + 6.8*s)
    return value * visibility(x, y, clockwise_edges, soft) if clockwise_edges else value



def _saved_sources(records, defaults, transforms, hidden, roots, *, radial=False):
    """Collect source lights and the enabled saved polygons within their planar footprint."""
    import math
    from collections import defaultdict
    from scene import TransformError, finite_vector, radians

    def component(record, name):
        if name in record.get("missingComponents", ()):
            return None
        base = defaults.get(record["prototype"], {}).get(name)
        saved = record["components"].get(name)
        if base is None and saved is None:
            return None
        return {**(base or {}), **(saved or {})}

    from planet_charon_lamps import LAMPS, REACH, valid_lamp
    reach = REACH if radial else .75
    buckets = defaultdict(list)
    sources = []
    for uid, record in records.items():
        if uid in hidden or (record["prototype"] not in LAMPS if radial else record["prototype"] != "RMCGlowshroom"):
            continue
        light = component(record, "PointLight")
        if not light or not light.get("enabled", True):
            continue
        # This presentation is specific to the stock ConeQuad lamp and its source falloff.
        if radial:
            if not valid_lamp(record["prototype"],light):
                continue
        elif (light.get("lightMask") != "ConeQuad" or float(light.get("radius", 0)) != 1.25
                or str(light.get("color", "")).lower() not in ("#cff593", "#cff593ff")
                or float(light.get("falloff", 6.8)) != 6.8 or float(light.get("curveFactor", 0)) != 0
                or float(light.get("softness", 1)) != 1 or light.get("maskAutoRotate", False)
                or radians(light.get("rotation", 0)) != 0):
            continue
        try:
            x, y, yaw, root = transforms.resolve(uid)
        except TransformError:
            continue
        if root not in roots:
            continue
        ox, oy = finite_vector(light.get("offset", "0,0"))
        x += math.cos(yaw)*ox - math.sin(yaw)*oy
        y += math.sin(yaw)*ox + math.cos(yaw)*oy
        src = dict(uid=uid, x=x, y=y, energy=float(light.get("energy", 1)), edges=set(),
                   shadows=light.get("castShadows", True))
        if radial:
            # CMU14 - carry each validated source radius into the shared light pass.
            src["radius"] = float(light["radius"])
            src["color"] = LAMPS[record["prototype"]]
        sources.append(src)
        buckets[root, math.floor(x / 4), math.floor(y / 4)].append(src)
    if not sources:
        return buckets

    for uid, record in records.items():
        if uid in hidden:
            continue
        oc = component(record, "Occluder")
        if oc is None or not oc.get("enabled", True):
            continue
        try:
            x, y, yaw, root = transforms.resolve(uid)
        except TransformError:
            continue
        polygon = oc.get("polygon", ("-.5,.5", ".5,.5", ".5,-.5", "-.5,-.5"))
        if isinstance(polygon, dict):
            polygon = polygon["vertices"]
        c, s = math.cos(yaw), math.sin(yaw)
        world = [(x+c*u-s*v, y+s*u+c*v) for u, v in map(finite_vector, polygon)]
        if len(world) < 3:
            continue
        segments = list(zip(world, world[1:] + world[:1]))
        if sum(ax*by-bx*ay for (ax, ay), (bx, by) in segments) > 0:
            segments = [(b, a) for a, b in segments]
        xs, ys = zip(*world)
        for i in range(math.floor((min(xs)-reach)/4), math.floor((max(xs)+reach)/4)+1):
            for j in range(math.floor((min(ys)-reach)/4), math.floor((max(ys)+reach)/4)+1):
                for src in buckets.get((root,i,j), ()):
                    if not src["shadows"]:
                        continue
                    for (ax,ay),(bx,by) in segments:
                        px, py = src["x"], src["y"]
                        dx, dy = bx-ax, by-ay
                        length2 = dx*dx + dy*dy
                        if not length2:
                            continue
                        along = min(1, max(0, ((px-ax)*dx + (py-ay)*dy)/length2))
                        if math.hypot(ax + along*dx - px, ay + along*dy - py) < reach:
                            src["edges"].add((ax-px, ay-py, bx-px, by-py))
    for src in sources:
        src["edges"] = tuple(sorted(src["edges"]))
    return buckets


def receiver_light(buckets, root, world_x, world_y, mask_file):
    """Sample a shaded sprite or model footprint in world tile coordinates."""
    import math

    world_x, world_y = np.broadcast_arrays(world_x, world_y)
    field = np.zeros(world_x.shape, dtype=float)
    if not field.size:
        return field

    # A 1.25-tile light at the stock lighting height of 1 reaches .75 tiles.
    for i in range(math.floor((world_x.min()-.75)/4), math.floor((world_x.max()+.75)/4)+1):
        for j in range(math.floor((world_y.min()-.75)/4), math.floor((world_y.max()+.75)/4)+1):
            for src in buckets.get((root, i, j), ()):
                dx, dy = world_x-src["x"], world_y-src["y"]
                if np.any(dx*dx + dy*dy < .75**2):
                    field += src["energy"] * contribution(dx, dy, mask_file, src["edges"])
    return field


# ColonyArchitecture's opaque connected crowns and three 32-column facade bands.
COLONY_CROWNS = {"CMU3DSolarisReinforcedStructuralWall", "CMU3DMetalStructuralWall"}


def colony_wall_edges(model):
    """Sample the incident field at each original sill, panel and head texel center."""
    edges = {}
    u = (np.arange(32) + .5) / 32
    for part in model["parts"][4:]:
        if not part.get("surface"):
            continue
        left, bottom, _ = map(float, part["min"].split(","))
        right, top, _ = map(float, part["max"].split(","))
        if part["surfaceAxis"] == "XZ":
            x = left + u * (right - left)
            y = top if bottom > 0 else bottom
        elif part["surfaceAxis"] == "YZ":
            x = right if left > 0 else left
            y = top - u * (top - bottom)
        else:
            continue
        column = np.clip(np.floor(16 + 32*x), 0, 31).astype(int)
        row = np.clip(np.floor(16 - 32*y), 0, 31).astype(int)
        edges[part["label"]] = (32*row + column).tolist()
    return edges


def wall_edges(model):
    """Map each vertical rock strip column to the nearest texel on the tile perimeter."""
    # CMU14 - handle both YAML strings and validated model vectors.
    from placement import vector
    if model["id"] in COLONY_CROWNS:
        return colony_wall_edges(model)
    edges = {}
    for part in model["parts"][4:]:
        if part["label"] not in {"south rock face", "north rock face", "west outcrop face", "east outcrop face"}:
            continue
        # CMU14 prior: x, y, _ = map(float, part["min"].split(","))
        x, y, _ = vector(part["min"])
        if part["surfaceAxis"] == "XZ":
            start, step = (0 if y > 0 else 31*32), 1
        else:
            start, step = (31 if x > 0 else 0), 32
        edges[part["label"]] = (start, step)
    return edges


def light_scenery(instances, library, transforms, buckets, mask_file):
    """Sample eligible sources after saved pose and overlap selection."""
    import base64

    yy, xx = np.mgrid[:32,:32]
    u, v = (xx+.5)/32, 1-(yy+.5)/32
    from planet_glow_minerals import SMALL_RECEIVERS, small_mapping
    from planet_glow_minerals import SHRUB_MODELS, shrub_mapping, rock_rectangles, rock_projection
    from planet_outdoor_appearance import STRATA_PREFIX
    for item in instances:
        model_id = item.get("modelId")
        small = model_id in SMALL_RECEIVERS and library is not None and model_id in library
        # CMU14 - preserve saved mineral colors.
        # CMU14 prior: rock = model_id == "CMU3DPlanetRMCRockColourable1"
        rock = (model_id == "CMU3DPlanetRMCRockColourable1" or
                (model_id or "").startswith("CMU3DPlanetRMCRockColourable1Tint"))
        shrub = model_id in SHRUB_MODELS and library is not None and model_id in library
        grass = (item.get("prototype") == "RMCGrassa1" and (model_id or "").startswith(STRATA_PREFIX)
                 and library is not None and model_id in library)
        terrain = (model_id or "").startswith("CMU3DPlanetTerrain") or model_id == "CMU3DSandstoneTempleRunedStructuralWall"
        crown = (item.get("cornerStates") and (terrain or model_id in COLONY_CROWNS)
                 and library is not None and model_id in library)
        grate = (model_id == "CMU3DInheritedStructureCMCatwalkShivaCloud" and library is not None
                 and model_id in library and all(p.get("surfaceAxis") == "XY" for p in library[model_id]["parts"]))
        edge = (item.get("prototype") == "RMCPlatformKutjevoRock" and library is not None
                and model_id in library and library[model_id].get("referenceState") == "kutjevo_rock")
        tray = (model_id in ("CMU3DHydroponicsTray", "CMU3DPlanetPortableTray") and library is not None and model_id in library
                and library[model_id].get("referenceState") == "hydrotray3")
        web = (model_id == "CMU3DPlanetCobweb1" and item.get("spriteState") == "cobweb1"
               and library is not None and model_id in library)
        gate = model_id == "CMU3DPlanetTorii" and library is not None and model_id in library
        tree = (model_id or "").startswith("CMU3DPlanetCemeteryTree") and library is not None and model_id in library
        # CMU14 prior: if not (tree or gate or web or small or rock or shrub or grass or crown or grate or edge or tray):
        # CMU14 - only the saved shards use this 32px XY effect. Live puddles resolve separately.
        shards = (model_id == "CMU3DPlanetSavedPuddleShards" and library is not None
                  and model_id in library and item.get("outdoorPresentation") == "saved puddle sprite")
        if not (tree or gate or web or small or rock or shrub or grass or crown or grate or edge or tray or shards):
            continue
        preview = small and item.get("prototype") == "FloraGreyStalagmite" and item.get("matchKind") == "scenery-preview"
        if not preview and item.get("matchKind") != "exact":
            continue
        x, y, _, root = transforms.resolve(item["id"])
        if small:
            dx, dy = item.get("materialOffset", (0, 0))
            x, y = x+dx, y+dy
        if tree:
            # All three 128px sprites have noRot and a (1, 1.5) source offset.
            j, i = np.mgrid[:128, :128]
            field = receiver_light(buckets, root, x-1+(i+.5)/32, y+3.5-(j+.5)/32, mask_file)
        elif gate:
            # A 64px frame centered half a tile north of the fixture origin.
            j, i = np.mgrid[:64, :64]
            right, up = (i+.5)/32-1, 1.5-(j+.5)/32
            yaw = item.get("renderYaw", item["yaw"])
            c, s = np.cos(yaw), np.sin(yaw)
            field = receiver_light(buckets, root, x+c*right-s*up, y+s*right+c*up, mask_file)
        # CMU14 prior: elif web or grate or edge or (small and library[model_id].get("useEntityRotation")):
        elif shards or web or grate or edge or (small and library[model_id].get("useEntityRotation")):
            yaw = item.get("renderYaw", item["yaw"])
            c, s = np.cos(yaw), np.sin(yaw)
            field = receiver_light(buckets, root, x+c*(u-.5)-s*(v-.5), y+s*(u-.5)+c*(v-.5), mask_file)
        else:
            field = receiver_light(buckets, root, x+u-.5, y+v-.5, mask_file)
        if not field.any():
            continue
        if tree:
            rectangles = {}
            bottom = 81 if model_id.endswith("Roots") else 209
            for part in library[model_id]["parts"]:
                left, _, low = map(float, part["min"].split(","))
                right, _, high = map(float, part["max"].split(","))
                rectangles[part["label"]] = (round(32+32*left), round(bottom-32*high),
                                             round(32+32*right), round(bottom-32*low))
            mapping = dict(width=128, height=128, sourceRects=rectangles)
        elif gate:
            rectangles = {}
            for part in library[model_id]["parts"]:
                if not part.get("surface"):
                    continue
                left, _, low = map(float, part["min"].split(","))
                right, _, high = map(float, part["max"].split(","))
                rectangles[part["label"]] = ((0, 60, 64, 64) if part["surfaceAxis"] == "XY" else
                    (round(32+32*left), round(64-32*high), round(32+32*right), round(64-32*low)))
            mapping = dict(width=64, height=64, sourceRects=rectangles)
        elif small:
            mapping = small_mapping(library[model_id], field)
        elif rock:
            mapping = dict(sourceRects=rock_rectangles(), projection=rock_projection())
        # CMU14 prior: elif web or crown or grate or edge or tray:
        elif shards or web or crown or grate or edge or tray:
            # IconSmooth crops divide a tile into unequal north and south bands.
            rectangles = {}
            parts = library[model_id]["parts"]
            for part in parts[:4] if crown else parts:
                if not part.get("surface"):
                    continue
                left, low, _ = map(float, part["min"].split(","))
                right, high, _ = map(float, part["max"].split(","))
                rectangles[part["label"]] = (round(16+32*left), round(16-32*high),
                                             round(16+32*right), round(16-32*low))
            # CMU14 prior: mapping = dict(sourceRects=rectangles, byPart=not web)
            mapping = dict(sourceRects=rectangles, byPart=not (web or shards))
            if web:
                mapping["animatedStrips"] = True
            if crown:
                mapping["wallEdges"] = wall_edges(library[model_id])
        elif grass:
            mapping = dict(sourceRects={part["label"]: (0, 0, 32, 32) for part in library[model_id]["parts"]})
        else:
            mapping = shrub_mapping(library[model_id], field)
        peak = float(field.max())
        if peak > 0:
            encoded = np.rint(field*(65535/peak)).astype("<u2").tobytes()
            item["glowshroomReceiver"] = dict(peak=peak, samples=base64.b64encode(encoded).decode(),
                                               **mapping)


# CMU14 - short vegetation uses either upright RSI strips or horizontal ground paint.
GROUND_PLANTS = frozenset({
    "Decals/Flora/flora_flowers.rsi", "Decals/Flora/flora_grass.rsi",
    "_RMC14/Structures/Flora/tallgrass_desert.rsi",
    "_RMC14/Structures/Flora/Grass/desert_lightgrass.rsi",
})


def short_plant_mapping(model, upright):
    from placement import vector
    from planet_glow_minerals import shrub_source

    rects = {}
    if upright:
        state = model["referenceState"]
        # bushg3 bakes its last four rows separately on a horizontal shadow plane.
        foot = 26 if state == "bushg3" else shrub_source(state)[2]
    for index, part in enumerate(model["parts"]):
        if not upright and not part.get("surface"):
            continue
        left, low, bottom = vector(part["min"])
        right, high, top = vector(part["max"])
        if upright and part.get("surfaceAxis") != "XY":
            y0, y1 = foot-32*top, foot-32*bottom
        else:
            y0, y1 = 16-32*high, 16-32*low
        rects[str(index) if upright else part["label"]] = (
            round(16+32*left), round(y0), round(16+32*right), round(y1))
    if upright:
        return dict(sourceRects=rects, byIndex=True, projection=dict(center=16, bottom=foot, rise=1))
    return dict(sourceRects=rects, byPart=True, groundPlants=True)


# CMU14 - full sprite extents for mapped trees, including their original noRot offsets.
TREE_OFFSETS = {
    "Objects/Decoration/Flora/flora_treeslarge.rsi": 1.55,
    "Objects/Decoration/Flora/flora_trees.rsi": .9,
    "_RMC14/Objects/Flora/flora_treealien.rsi": .7,
    "_RMC14/Structures/Flora/Trees/joshua.rsi": .9,
    "_RMC14/Objects/Flora/dam.rsi": 0.,
}


@lru_cache(maxsize=32)
def tree_frame(rsi, state):
    from build_models import resource_file

    with Image.open(resource_file(rsi) / (state + ".png")) as image:
        alpha = np.asarray(image.convert("RGBA"))[:, :, 3]
        # Broadleaf models separate translucent pixels into a ground shadow.
        mask = alpha == 255 if rsi.startswith("Objects/Decoration/Flora/") else alpha > 0
        bottom = int(np.nonzero(mask)[0].max()) + 1
        return image.width, image.height, bottom


def tree_mapping(model, width, height, bottom):
    from placement import vector

    rectangles = {}
    center = width//2
    for index, part in enumerate(model["parts"]):
        if part.get("surfaceAxis") == "XY":
            rectangles[str(index)] = (0, 0, width, height)
            continue
        left, _, low = vector(part["min"])
        right, _, high = vector(part["max"])
        rectangles[str(index)] = (round(center+32*left), round(bottom-32*high),
                                  round(center+32*right), round(bottom-32*low))
    return dict(sourceRects=rectangles, byIndex=True, width=width, height=height,
                projection=dict(center=center, bottom=bottom, rise=1))


# CMU14 - terrain and vine source coordinates are local to the placed tile.
def light_terrain(instances, library, transforms, cones, radial, mask_file):
    import base64
    import math
    from placement import vector
    from planet_charon_lamps import sample

    if not library or not radial:
        return
    nearby = {(root, i+dx, j+dy) for root, i, j in radial
              for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    # CMU14 - a large crown can reach four tiles north before lamp falloff.
    tree_nearby = {(root, i+dx, j+dy) for root, i, j in radial
                   for dx in range(-2, 3) for dy in range(-2, 3)}
    yy, xx = np.mgrid[:32, :32]
    u, v = (xx-15.5)/32, (15.5-yy)/32
    for item in instances:
        vine = item.get("prototype") in ("CMVinesLight", "CMVinesHeavy")
        # CMU14 - aliases can share an exact bush model and its source frame.
        model = library.get(item.get("modelId"))
        if not model:
            continue
        rsi = (model.get("referenceRsi") or "").removeprefix("/Textures/")
        upright = rsi == "Decals/Flora/flora_bushes.rsi"
        plant = upright or rsi in GROUND_PLANTS
        # CMU14 prior: if vine:
        # CMU14 - unresolved random trees have no selected source frame.
        tree = rsi in TREE_OFFSETS and model.get("id", "").startswith((
            "CMU3DBroadleafTree", "CMU3DPlanetTree", "CMU3DPlanetBonsaiTree",
            "CMU3DPlanetRMCAlienTree", "CMU3DPlanetRMCTreeJoshua"))
        # CMU14 prior: if plant:
        if tree:
            if item.get("matchKind") != "exact" and not (
                    item.get("matchKind") == "scenery-preview" and
                    item.get("randomSpriteState") == model.get("referenceState")):
                continue
        elif plant:
            if item.get("matchKind") != "exact" or item.get("glowshroomReceiver"):
                continue

        elif vine:
            if item.get("matchKind") not in ("exact", "scenery-preview") or not item.get("randomSpriteState"):
                continue
        elif (item.get("modelId") not in ("CMU3DPlanetTerrainJungle", "CMU3DPlanetTerrainCave")
              or not item.get("cornerStates") or item.get("matchKind") != "exact"):
            continue
        # CMU14 prior: model = library.get(item.get("modelId"))
        # CMU14 prior: if not model or model.get("referencePrototype") != item["prototype"]:
        # CMU14 prior: if not plant and model.get("referencePrototype") != item["prototype"]:
        if not (plant or tree) and model.get("referencePrototype") != item["prototype"]:
            continue
        x, y, _, root = transforms.resolve(item["id"])
        # CMU14 prior: if (root, math.floor(x/4), math.floor(y/4)) not in nearby:
        if (root, math.floor(x/4), math.floor(y/4)) not in (tree_nearby if tree else nearby):
            continue
        yaw = item.get("renderYaw", item["yaw"])
        c, s = math.cos(yaw), math.sin(yaw)
        # CMU14 prior: wx, wy = x+c*u-s*v, y+s*u+c*v
        if tree:
            width, height, bottom = tree_frame(rsi, model["referenceState"])
            rows, cols = np.mgrid[:height, :width]
            right = (cols+.5-width/2)/32
            up = TREE_OFFSETS[rsi]+(height/2-rows-.5)/32
            wx, wy = x+c*right-s*up, y+s*right+c*up
        else:
            wx, wy = x+c*u-s*v, y+s*u+c*v
        field = sample(radial, root, wx, wy)
        if not field.any():
            continue
        if cones:
            field += receiver_light(cones, root, wx, wy, mask_file)[..., None]*glow_color()
        # CMU14 - share the original per-pixel lamp field across the plant geometry.
        # CMU14 prior: if plant:
        # CMU14 prior:             peak = float(field.max())
        if plant or tree:
            mapping = tree_mapping(model, width, height, bottom) if tree else short_plant_mapping(model, upright)
            peak = float(field.max())
            data = np.rint(field*(65535/peak)).astype("<u2").tobytes()
            item["glowshroomReceiver"] = dict(peak=peak, samples=base64.b64encode(data).decode(),
                                               # CMU14 prior: radialRGB=True, **short_plant_mapping(model, upright))
                                               radialRGB=True, **mapping)
            continue
        rects = {}
        for part in model["parts"][:2 if vine else 4]:
            left, low, _ = vector(part["min"])
            right, high, _ = vector(part["max"])
            rects[part["label"]] = (round(16+32*left), round(16-32*high),
                                     round(16+32*right), round(16-32*low))
        peak = float(field.max())
        data = np.rint(field*(65535/peak)).astype("<u2").tobytes()
        light = dict(peak=peak, samples=base64.b64encode(data).decode(),
                     sourceRects=rects, radialRGB=True, byPart=True)
        if vine:
            # Vertical curtains use the last row, right column, reversed
            # first row and reversed left column in their local frame.
            light["vine"] = True
            light["wallEdges"] = {f"Trailing vines {i}": side for i, side in enumerate((
                list(range(992, 1024)), list(range(1023, 0, -32)),
                list(range(31, -1, -1)), list(range(0, 1024, 32))))}
        else:
            light["wallEdges"] = wall_edges(model)
        item["glowshroomReceiver"] = light


# CMU14 - the three synchronized water frames share a tile-sized receiver.
def light_water(instances, library, transforms, cones, radial, mask_file):
    import base64
    import math
    from planet_charon_lamps import sample
    from planet_placed_liquids import PlacedWaterWaves

    if not library:
        return
    nearby = {(root, i+dx, j+dy) for root, i, j in cones.keys() | radial.keys()
              for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    yy, xx = np.mgrid[:32, :32]
    u, v = (xx-15.5)/32, (15.5-yy)/32
    for item in instances:
        if item.get("matchKind") != "exact" or item.get("prototype") not in PlacedWaterWaves.prototypes:
            continue
        model = library.get(item.get("modelId"))
        if not model or model.get("referencePrototype") != item["prototype"]:
            continue
        state = item.get("spriteState")
        pose = model.get("spriteStates", {}).get(state)
        if state != model.get("referenceState") or not pose or len(pose["frames"]) < 2:
            continue
        x, y, _, root = transforms.resolve(item["id"])
        if (root, math.floor(x/4), math.floor(y/4)) not in nearby:
            continue
        # The directional shore RSI is already selected. Only the residual
        # rotation of the actual placed plane belongs in the world transform.
        yaw = item.get("renderYaw", item["yaw"])
        c, s = math.cos(yaw), math.sin(yaw)
        wx, wy = x + c*u - s*v, y + s*u + c*v
        rgb = sample(radial, root, wx, wy)
        if cones:
            rgb += receiver_light(cones, root, wx, wy, mask_file)[..., None] * glow_color()
        peak = float(rgb.max())
        if peak <= 0:
            continue
        rects = {part["label"]: (0, 0, 32, 32) for frame in pose["frames"] for part in frame["parts"]}
        data = np.rint(rgb*(65535/peak)).astype("<u2").tobytes()
        item["glowshroomReceiver"] = dict(peak=peak, samples=base64.b64encode(data).decode(),
            sourceRects=rects, radialRGB=True, animatedStrips=True, waterWaves=True)


# CMU14 - include incident plant light on saved grid decals.
# CMU14 prior: def light_floor_tiles(tiles, palette, records, defaults, transforms, hidden, roots, mask_file, instances=(), library=None):
def light_floor_tiles(tiles, palette, records, defaults, transforms, hidden, roots, mask_file, instances=(), library=None,
                      decal_art=None, resources=None):
    """Attach a shared, albedo-independent local light field to affected floor materials."""
    import base64
    import hashlib
    import math
    from functools import lru_cache

    from planet_charon_lamps import LAMPS, light_plants, sample
    radial = {}
    if not LAMPS.keys().isdisjoint(defaults):
        radial = _saved_sources(records, defaults, transforms, hidden, roots, radial=True)
        if radial:
            light_plants(instances, library, transforms, radial)
    buckets = _saved_sources(records, defaults, transforms, hidden, roots)
    if not buckets and not radial:
        return
    # CMU14 - include incident plant light on saved grid decals.
    if decal_art:
        from planet_decal_light import light_decals
        light_decals(instances, decal_art, transforms, buckets, radial, mask_file, resources)
    # CMU14 - a water sprite can cover the entire lit floor underneath.
    light_water(instances, library, transforms, buckets, radial, mask_file)
    grids = {tile["grid"] for tile in tiles}
    grid_roots = {uid: transforms.resolve(uid)[3] for uid in grids}
    yy, xx = np.mgrid[:32,:32]
    u, v = (xx+.5)/32, 1-(yy+.5)/32
    if buckets:
        light_scenery(instances, library, transforms, buckets, mask_file)
    # CMU14 - combine short plant lights with any existing canopy light.
    light_terrain(instances, library, transforms, buckets, radial, mask_file)
    # Limit per-texel RGB work to buckets within reach of a colored point source.
    near = {(root,i+dx,j+dy) for root,i,j in radial for dx in (-1,0,1) for dy in (-1,0,1)}

    @lru_cache(maxsize=1024)
    def tile_field(dx, dy, yaw, edges):
        c, s = math.cos(yaw), math.sin(yaw)
        return contribution(dx+c*u-s*v, dy+s*u+c*v, mask_file, edges)

    for tile in tiles:
        x, y, yaw = tile["x"], tile["y"], tile["yaw"]
        c, s = math.cos(yaw), math.sin(yaw)
        cx, cy = x + (c-s)/2, y + (c+s)/2
        root = grid_roots[tile["grid"]]
        field = None
        for i in range(math.floor((cx-1.46)/4), math.floor((cx+1.46)/4)+1):
            for j in range(math.floor((cy-1.46)/4), math.floor((cy+1.46)/4)+1):
                for src in buckets.get((root,i,j), ()):
                    if math.hypot(cx-src["x"],cy-src["y"]) > 1.46:
                        continue
                    weight = tile_field(x-src["x"],y-src["y"],yaw,src["edges"]) * src["energy"]
                    field = weight if field is None else field+weight
        if (root,math.floor(cx/4),math.floor(cy/4)) in near:
            rgb = sample(radial,root,x+c*u-s*v,y+s*u+c*v)
            if np.any(rgb>0):
                field = rgb if field is None else rgb + field[...,None]*glow_color()
        if field is None or not np.any(field>0):
            continue
        slot = str(tile["palette"])
        flags = tile.get("rotationMirroring",0) & 7 if palette[slot].get("allowRotationMirror") else 0
        sx, sy = (31-xx if flags >= 4 else xx), yy
        for _ in range(flags % 4):
            sx, sy = 31-sy, sx
        # Scale each 16-bit field to its local peak so dim edge pixels retain precision.
        peak = float(field.max())
        encoded = np.empty(field.shape,dtype="<u2")
        encoded[sy,sx] = np.rint(field*(65535/peak)).astype("<u2")
        data = encoded.tobytes()
        variant = int(tile.get("variant", 0))
        key = f"{slot}:glow:{variant}:" + hashlib.sha256(peak.hex().encode() + data).hexdigest()[:24]
        if key not in palette:
            light = dict(variant=variant, peak=peak, samples=base64.b64encode(data).decode())
            if field.ndim == 3:
                light["channels"] = 3
            palette[key] = dict(palette[slot],glowshroomLight=light)
        tile["palette"] = key



def glow_color():
    c = np.array([207,245,147]) / 255
    return ((c + .055) / 1.055)**2.4


def emissive_image(albedo, light):
    """Decode scalar ConeQuad fields or combined linear RGB incident light."""
    import base64

    shape = (albedo.height, albedo.width) + ((3,) if light.get("channels") == 3 else ())
    samples = np.frombuffer(base64.b64decode(light["samples"]), dtype="<u2").reshape(shape)
    return emissive_field(albedo, samples * (light["peak"] / 65535))


def emissive_field(albedo, weight):
    """Encode per-texel incident light without changing the receiver's base paint or alpha."""
    def linear(rgb):
        return np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)

    rgb = linear(np.asarray(albedo.convert("RGB")) / 255)
    radiance = rgb * (weight if weight.ndim == 3 else weight[:, :, None] * glow_color())
    scale = max(float(radiance.max()), 1e-30)
    normalized = radiance / scale
    srgb = np.where(normalized <= .0031308, 12.92 * normalized, 1.055 * normalized ** (1/2.4) - .055)
    return Image.fromarray(np.rint(255*srgb).astype("uint8")), scale



def project_canopies(instances, variants):
    """Give the two exposed sides of each lit canopy independent incident fields."""
    import base64

    for item in instances:
        if item.get("modelId") not in ("CMU3DPlanetTerrainJungle", "CMU3DPlanetTerrainStrataJungle"):
            continue
        key = item.get("geometryKey")
        light = item.get("glowshroomReceiver")
        if not light or key not in variants:
            continue
        parts = variants[key]
        if len(parts) < 7 or parts[4]["label"] != "canopy front and rear":
            continue

        # The opaque canopy is narrower than its tile. Project the centers of the
        # 32 side texels onto the footprint before looking up the saved field.
        field = np.frombuffer(base64.b64decode(light["samples"]), dtype="<u2")
        # CMU14 - keep the three color channels together at each sampled column.
        if light.get("radialRGB"):
            field = field.reshape(-1, 3)
        light["canopyRelief"] = True
        columns = {}
        for part in parts[4:7]:
            left, bottom, _ = part["min"]
            right, top, _ = part["max"]
            if part["surfaceAxis"] == "XZ":
                xs = np.floor(16 + 32*left + (np.arange(32)+.5)*(right-left)).astype(int)
                columns["south canopy"] = int(16-32*bottom)*32 + xs
                columns["north canopy"] = int(16-32*top)*32 + xs
            elif part["surfaceAxis"] == "YZ":
                ys = np.floor(16 - 32*top + (np.arange(32)+.5)*(top-bottom)).astype(int)
                columns[part["label"]] = ys*32 + int(16+32*(left if left < 0 else right))
        edges = {label: indices.tolist() for label,indices in columns.items() if field[indices].any()}
        if not edges:
            continue
        light["wallEdges"] = edges
        if not ("south canopy" in edges or "north canopy" in edges):
            continue
        split = key + "/canopy"
        if split not in variants:
            canopy = parts[4]
            west, _, low = canopy["min"]
            east, _, high = canopy["max"]
            south = dict(canopy, label="south canopy", max=[east, 0, high])
            north = dict(canopy, label="north canopy", min=[west, 0, low])
            variants[split] = [*parts[:4], south, north, *parts[5:]]
        item["geometryKey"] = split
