"""Apply saved glowshroom irradiance to the authored source strips of placed rocks and shrubs."""
import base64
from copy import deepcopy
from functools import lru_cache
from io import BytesIO

import numpy as np
from PIL import Image

from author_planet_scenery import MINERAL_RISE, components, mineral_strips
from planet_glow_lighting import emissive_field


# First transparent row below the last painted pixel of each 32px frame.
SHRUB_ROWS = {"CMU3DPlanetRMCBushl1": 30, "CMU3DPlanetFernyBush01": 32,
              "CMU3DRMCBushi1": 30, "CMU3DRMCBushd1": 28, "CMU3DStalkyBush01": 32}


SHRUB_MODELS = set(SHRUB_ROWS)


@lru_cache(maxsize=5)
def shrub_source(state):
    from build_models import resource_file

    with Image.open(resource_file("Decals/Flora/flora_bushes.rsi") / (state + ".png")) as image:
        alpha = image.convert("RGBA").getchannel("A")
        _, top, _, bottom = alpha.getbbox()
        return np.asarray(alpha) > 0, top, bottom


SMALL_RECEIVERS = frozenset({
    "CMU3DPlanetTowercapLog", "CMU3DPlanetRMCGravestone1", "CMU3DPlanetRMCGraveCross",
    "CMU3DPlanetDecorStalagmite1",
    *(f"CMU3DPlanetFloraGreyStalagmitegrey_stalagmite{i}" for i in range(1, 7)),
})


@lru_cache(maxsize=len(SMALL_RECEIVERS))
def small_frame(rsi, state):
    from build_models import resource_file

    with Image.open(resource_file(rsi) / (state + ".png")) as image:
        painted = np.asarray(image.convert("RGBA"))[:, :, 3] > 0
    return painted


def small_mapping(model, field):
    """Use the selected frame, including disjoint mineral peaks and the log's three tiers."""
    painted = small_frame(model["referenceRsi"], model["referenceState"])
    field[~painted] = 0
    if "Stalagmite" in model["id"]:
        y, x = np.where(painted)
        rectangles = {f"mineral {index} face {column}": rect
                      for index, group in enumerate(components(zip(x.tolist(), y.tolist())), 1)
                      for column, _, rect in mineral_strips(group)}
    else:
        rectangles = {}
        for part in model["parts"]:
            if not part.get("surface"):
                continue
            if part["surfaceAxis"] == "XY":
                rectangles[part["label"]] = (0, 0, 32, 32)
                continue
            left, _, low = map(float, part["min"].split(","))
            right, _, high = map(float, part["max"].split(","))
            rectangles[part["label"]] = (round(16 + 32*left), round(32 - 32*high),
                                          round(16 + 32*right), round(32 - 32*low))
    return dict(sourceRects=rectangles)


def shrub_mapping(model, field):
    """Project solid stems onto the same sprite plane as the leaf textures."""
    painted, _, bottom = shrub_source(model["referenceState"])
    field[~painted] = 0
    assert bottom == SHRUB_ROWS[model["id"]]
    return dict(sourceRects=shrub_rectangles(model),
                projection=dict(center=16, bottom=bottom, rise=1, shrub=True))


def shrub_rectangles(model):
    """Read both raw YAML vectors and validated scene geometry."""
    def vector(value):
        return tuple(map(float, value.split(","))) if isinstance(value, str) else value

    bottom = SHRUB_ROWS[model["id"]]
    rectangles = {}
    for part in model["parts"]:
        if part.get("surfaceAxis") != "XZ" or not part.get("surface"):
            continue
        left, _, low = vector(part["min"])
        right, _, high = vector(part["max"])
        rectangles[part["label"]] = (round(16 + 32*left), round(bottom - 32*high),
                                      round(16 + 32*right), round(bottom - 32*low))
    return rectangles


@lru_cache(maxsize=1)
def rock_rectangles():
    from build_models import resource_file

    with Image.open(resource_file("_RMC14/Structures/Flora/rocks.rsi") / "rock_1.png") as source:
        y, x = np.where(np.asarray(source.convert("RGBA"))[:, :, 3] > 0)
    return {f"mineral {index} face {column}": rect
            for index, group in enumerate(components(zip(x.tolist(), y.tolist())), 1)
            for column, _, rect in mineral_strips(group)}


def rock_projection():
    """Right and up in model space correspond to source columns and inverted rows."""
    return dict(center=16, bottom=max(rect[3] for rect in rock_rectangles().values()), rise=MINERAL_RISE)


def projected_frame(node, primitive, material, field, document, binary, data, projection):
    tx, ty, tz = node["translation"]
    sx, sy, sz = node["scale"]
    if projection.get("canopy"):
        # The ellipsoid turns around its own center. Apply the glTF Y-axis
        # rotation to its XZ footprint before sampling the horizontal field.
        _, y, _, w = node.get("rotation", (0, 0, 0, 1))
        cosine, sine = 1-2*y*y, 2*y*w
        matrix = np.array([[cosine, -sine], [sine, cosine]])
        center = np.array([16+32*tx, 16+32*tz])
        extent = np.array([32*sx, 32*sz]) @ np.abs(matrix)
    else:
        center = np.array([projection["center"]+32*tx, projection["bottom"]-32*ty/projection["rise"]])
        extent = np.array([32*sx, 32*sy/projection["rise"]])
    # A reconstructed min/max at an integer texel can differ by a few ULPs.
    left, top = np.floor(center-extent/2 + 1e-9).astype(int)
    right, bottom = np.ceil(center+extent/2 - 1e-9).astype(int)
    weight = field[top:bottom, left:right]
    if not weight.any():
        return None
    pos = document["accessors"][primitive["attributes"]["POSITION"]]
    view = document["bufferViews"][pos["bufferView"]]
    start = view.get("byteOffset", 0) + pos.get("byteOffset", 0)
    points = np.frombuffer(binary, "<f4", count=3*pos["count"], offset=start).reshape(-1,3)
    # glTF Y is the model's height. Project back onto the original source plane
    # before interpolating so the curved surface retains the original texel boundaries.
    if projection.get("canopy"):
        offset = (points[:,[0,2]] * [32*sx, 32*sz]) @ matrix
    else:
        offset = points[:,:2]*extent*[1,-1]
    uv = (offset + center-[left,top]) / [right-left,bottom-top]
    encoded = uv.astype("<f4").tobytes()
    data.extend(bytes(-len(data) % 4))
    views, accessors = document["bufferViews"], document["accessors"]
    primitive["attributes"]["TEXCOORD_0"] = len(accessors)
    accessors.append(dict(bufferView=len(views), componentType=5126, count=len(uv), type="VEC2"))
    views.append(dict(buffer=0, byteOffset=len(data), byteLength=len(encoded), target=34962))
    data.extend(encoded)
    color = material["name"]
    return Image.new("RGB", (right-left, bottom-top), color), weight


def attach(document, binary, templates, selected, geometry_key, clips=()):
    """Keep each animated receiver's light separate from unlit copies of the same pose."""
    frames = []
    tracks = []
    for entity in selected:
        if not (entity.get("glowshroomReceiver") or {}).get("animatedStrips"):
            continue
        key = geometry_key(entity)
        clip = next((clip for clip in clips if key in clip.poses), None)
        if clip is None:
            continue
        keys, delays = clip.poses[key]
        poses = [entity] + [dict(entity, lightFrame=frame) for frame in keys[1:]]
        frames.extend(poses[1:])
        tracks.append((clip, poses, keys, delays))

    def frame_key(entity):
        return entity["lightFrame"] if "lightFrame" in entity else geometry_key(entity)

    binary, overrides = _attach_frames(document, binary, templates, [*selected, *frames], frame_key)
    for clip, poses, keys, delays in tracks:
        lit = [overrides.get(id(pose), key) for pose, key in zip(poses, keys)]
        if lit == keys:
            continue
        if lit[0] == keys[0]:
            # Even a fully dark first frame needs a distinct clip if a later frame lights up.
            first = poses[0]
            lit[0] = f"{keys[0]}:glow:{first.get('sceneKey', first['id'])}"
            templates[lit[0]] = templates[keys[0]]
            overrides[id(first)] = lit[0]
        clip.poses[lit[0]] = lit, delays
    return binary, overrides


def _attach_frames(document, binary, templates, selected, geometry_key):
    receivers = [entity for entity in selected if "sourceRects" in (entity.get("glowshroomReceiver") or {})]
    if not receivers:
        return binary, {}
    overrides = {}
    data = bytearray(binary)
    # CMU14 - reuse identical geometry and light for repeated bush and water poses.
    shared_frames = {}
    for entity in receivers:
        light = entity["glowshroomReceiver"]
        signature = None
        # CMU14 prior: if entity["modelId"] == "CMU3DPlanetRMCAlienBush1" and light.get("animatedStrips"):
        if light.get("animatedStrips") and (light.get("waterWaves") or entity["modelId"] == "CMU3DPlanetRMCAlienBush1"):
            signature = (geometry_key(entity), light["peak"], light["samples"])
            if signature in shared_frames:
                overrides[id(entity)] = shared_frames[signature]
                continue
        shape = (light.get("height", 32), light.get("width", 32))
        if light.get("radialRGB"):
            shape += (3,)
        field = np.frombuffer(base64.b64decode(light["samples"]), "<u2").reshape(shape) * (light["peak"]/65535)
        original = geometry_key(entity)
        nodes = deepcopy(templates[original])
        changed = False
        # CMU14 prior: for node in nodes:
        # CMU14 prior:             rect = light["sourceRects"].get(node["name"])
        # CMU14 - repeated pitcher bands use their stable model order.
        for index, node in enumerate(nodes):
            rect = light["sourceRects"].get(str(index) if light.get("byIndex") else node["name"])
            edge = light.get("wallEdges", {}).get(node["name"])
            projection = light.get("projection")
            # CMU14 - split vine patches are horizontal runs of original source paint.
            if light.get("vine") and node["name"].startswith("CMU3DPlanetVinesSurface"):
                projection = {"canopy": True}
            # CMU14 - solid leaves rising above the ground use the same XY projection.
            if light.get("groundPlants") and rect is None:
                projection = {"canopy": True}
            if light.get("canopyRelief") and " foliage relief " in node["name"]:
                projection = {"canopy": True}
            cap = rect is None and projection and (projection.get("canopy") or projection.get("shrub")
                                                     or " cap facet " in node["name"])
            # CMU14 prior: if edge is not None and len(edge) == 32:
            # CMU14 - flat-color boxes need projected UVs for the emissive texture.
            if light.get("byIndex"):
                primitive = document["meshes"][node["mesh"]]["primitives"][0]
                cap = "baseColorTexture" not in document["materials"][primitive["material"]]["pbrMetallicRoughness"]
            if edge is not None and len(edge) == 32:
                # CMU14 prior: weight = field.ravel()[edge][None, :]
                weight = field.reshape((-1, *field.shape[2:]))[edge][None, :]
            elif edge is not None:
                start, step = edge
                # CMU14 prior: weight = field.ravel()[start::step][:32][None, :]
                weight = field.reshape((-1, *field.shape[2:]))[start::step][:32][None, :]
            elif rect is not None:
                left, top, right, bottom = rect
                weight = field[top:bottom, left:right]
            elif not cap:
                continue
            if not cap and not weight.any():
                continue
            mesh = deepcopy(document["meshes"][node["mesh"]])
            for primitive in mesh["primitives"]:
                paint = deepcopy(document["materials"][primitive["material"]])
                if cap:
                    frame = projected_frame(node, primitive, paint, field, document, binary, data, projection)
                    if frame is None:
                        continue
                    albedo, weight_on_paint = frame
                    if not document.get("samplers"):
                        document["samplers"] = [dict(magFilter=9728, minFilter=9728, wrapS=33071, wrapT=33071)]
                    texture = {"sampler": 0}
                else:
                    index = paint["pbrMetallicRoughness"]["baseColorTexture"]["index"]
                    texture = document["textures"][index]
                    view = document["bufferViews"][document["images"][texture["source"]]["bufferView"]]
                    start = view.get("byteOffset", 0)
                    with Image.open(BytesIO(binary[start:start+view["byteLength"]])) as image:
                        albedo = image.convert("RGBA")
                    mask = np.asarray(albedo)[:, :, 3] > 0
                    weight_on_paint = weight * (mask[...,None] if weight.ndim == 3 else mask)
                    if not weight_on_paint.any():
                        continue
                emission, peak = emissive_field(albedo, weight_on_paint)
                payload = BytesIO()
                emission.save(payload, format="PNG")
                data.extend(bytes(-len(data) % 4))
                views = document["bufferViews"]
                image_id = len(document.setdefault("images", []))
                document["images"].append(dict(bufferView=len(views), mimeType="image/png", name=node["name"]+" glow"))
                views.append(dict(buffer=0, byteOffset=len(data), byteLength=payload.tell()))
                data.extend(payload.getvalue())
                tint = paint["pbrMetallicRoughness"]["baseColorFactor"][:3] if not cap else [1]*3
                paint.update(emissiveTexture=dict(index=len(document.setdefault("textures", []))),
                             emissiveFactor=[channel*peak for channel in tint])
                document["textures"].append({**texture, "source": image_id})
                primitive["material"] = len(document["materials"])
                document["materials"].append(paint)
                changed = True
            if mesh != document["meshes"][node["mesh"]]:
                node["mesh"] = len(document["meshes"])
                document["meshes"].append(mesh)
        if changed:
            key = f"{original}:glow:{entity.get('sceneKey', entity['id'])}"
            templates[key] = nodes
            overrides[id(entity)] = key
            if signature is not None:
                shared_frames[signature] = key
    if not overrides:
        return binary, overrides
    document["buffers"][0]["byteLength"] = len(data)
    return bytes(data), overrides
