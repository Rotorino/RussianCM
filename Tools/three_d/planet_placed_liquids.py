"""Place source animation frames under their saved environmental entity roots."""
import struct

from planet_outdoor_appearance import FOG_IDS, liquid_frames


class _PlacedAnimation:
    # CMU14 - a door transition holds its final frame.
    repeat_first = True
    replace_base_frame = False

    def source_frames(self, entity, model, key):
        raise NotImplementedError

    def __init__(self, selected, library, geometry, occurrences, geometry_key):
        self.poses = {}
        self.tracks = {}
        for entity in selected:
            key = geometry_key(entity)
            model = library[entity["modelId"]]
            if key in self.poses:
                continue
            pose = self.source_frames(entity, model, key)
            if pose is None:
                continue
            frames, delays = pose
            if self.replace_base_frame:
                geometry[key] = frames[0]
            keys = [key]
            for index, parts in enumerate(frames[1:], 1):
                frame_key = f"{key}:{self.frame_name}-frame:{index}"
                geometry[frame_key] = parts
                occurrences[frame_key] = occurrences[key]
                keys.append(frame_key)
            self.poses[key] = keys, tuple(delays)

    def attach(self, nodes, root, key, templates, attach_mesh):
        """Return true after attaching the full clip in the chosen export mode."""
        if key not in self.poses:
            return False
        keys, delays = self.poses[key]
        children = []
        for index, frame_key in enumerate(keys):
            node = len(nodes)
            children.append(node)
            nodes.append({"name": f"{self.frame_name.title()} frame {index}", "scale": [int(index == 0)] * 3})
            attach_mesh(node, frame_key, templates[frame_key])
            self.tracks.setdefault(delays, {}).setdefault(index, []).append(node)
        nodes[root]["children"] = children
        return True

    def encode(self, document, binary):
        if not self.tracks:
            return binary
        data = bytearray(binary)

        def accessor(values, kind, width):
            data.extend(b"\0" * (-len(data) % 4))
            view = {"buffer": 0, "byteOffset": len(data), "byteLength": 4 * len(values)}
            data.extend(struct.pack(f"<{len(values)}f", *values))
            record = {"bufferView": len(document["bufferViews"]), "componentType": 5126,
                      "count": len(values) // width, "type": kind}
            if kind == "SCALAR":
                record.update(min=[values[0]], max=[values[-1]])
            document["bufferViews"].append(view)
            document["accessors"].append(record)
            return len(document["accessors"]) - 1

        clip = {"name": self.clip_name, "samplers": [], "channels": []}
        for delays, groups in self.tracks.items():
            times = [0.]
            for delay in delays:
                times.append(times[-1] + delay)
            clock = accessor(times, "SCALAR", 1)
            # CMU14 - looping clips return to frame zero, transitions hold the last frame.
            # CMU14 prior: sequence = [*range(len(delays)), 0]
            sequence = [*range(len(delays)), 0 if self.repeat_first else len(delays) - 1]
            for index, nodes in groups.items():
                values = [int(frame == index) for frame in sequence for _ in range(3)]
                sampler = len(clip["samplers"])
                clip["samplers"].append({"input": clock, "output": accessor(values, "VEC3", 3),
                                         "interpolation": "STEP"})
                clip["channels"].extend({"sampler": sampler, "target": {"node": n, "path": "scale"}} for n in nodes)
        document.setdefault("animations", []).append(clip)
        document["buffers"][0]["byteLength"] = len(data)
        return bytes(data)


class PlacedLiquids(_PlacedAnimation):
    frame_name = "liquid"
    clip_name = "Planetary liquids"

    def source_frames(self, entity, model, key):
        if model.get("referencePrototype") not in ("FloorLavaEntity", "FloorWaterEntity") or not model.get("liquidCornerFrames"):
            return None
        mask = entity.get("connectionMask")
        if mask is None:
            prefix = model["id"] + ":corners:"
            saved_mask = key.removeprefix(prefix) if key.startswith(prefix) else ""
            mask = int(saved_mask) if saved_mask.isdecimal() else 0
        return liquid_frames(model, mask), model["liquidFrameDelays"]


class PlacedSourceState(_PlacedAnimation):
    def __init__(self, prototype, state, frame_name, selected, library, geometry, occurrences, geometry_key):
        self.prototype = prototype
        self.clip_name = state
        self.frame_name = frame_name
        super().__init__(selected, library, geometry, occurrences, geometry_key)

    def source_frames(self, entity, model, key):
        if model.get("referencePrototype") != self.prototype or entity.get("spriteState") != self.clip_name:
            return None
        pose = model.get("spriteStates", {}).get(self.clip_name)
        if not pose or len(pose["frames"]) < 2:
            return None
        return [frame["parts"] for frame in pose["frames"]], pose["delays"]


class PlacedCobwebs(PlacedSourceState):
    def __init__(self, prototype, selected, library, geometry, occurrences, geometry_key):
        super().__init__(prototype, prototype.lower(), "cobweb", selected, library, geometry, occurrences, geometry_key)


def placed_scenery_clips(selected, library, geometry, occurrences, geometry_key):
    states = {
        # CMU14 - animated source flower on a stationary pot.
        "PottedPlant26": ("plant-26", "flower"),
        "RMCAlienBush1": ("alienplant1", "alien bush"),
        "RMCHydroponicsLattice": ("hydro_tray", "root lattice"),
        "CMUHunterShipOverlayGroundMapSeashallowSouth": ("seashallow", "pool"),
        "RMCHybrisaProsperaSign": ("hybrisa_sign", "landing sign"),
        "Bonfire": ("burning", "bonfire"),
        "CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsFountainHeadFlowingSouthOffset0x13":
            ("fountain_head_flowing", "fountain"),
        "RMCMedalEmeraldService": ("icon", "emerald medal"),
    }
    groups = {prototype: [] for prototype in states}
    for entity in selected:
        prototype = entity.get("prototype")
        if prototype in groups:
            groups[prototype].append(entity)
    return [PlacedSourceState(prototype, *states[prototype], entities, library, geometry, occurrences, geometry_key)
            for prototype, entities in groups.items() if entities]


class PlacedWaterWaves(_PlacedAnimation):
    frame_name = "wave"
    clip_name = "Planet water waves"
    prototypes = {"RMCEntityDesertWaterShallow", "RMCEntityDesertWaterDeep",
                  "CMFloorShallowWaterEntity", "CMFloorDeepWaterEntity",
                  "RMCEntityDesertWaterShallowEdge", "RMCEntityDesertWaterShallowCorner",
                  "RMCEntityDesertWaterShallowCornerEdge"}

    def source_frames(self, entity, model, key):
        if model.get("referencePrototype") not in self.prototypes:
            return None
        state = entity.get("spriteState")
        if not state or state != model.get("referenceState"):
            return None
        pose = model.get("spriteStates", {}).get(state)
        if not pose or len(pose["frames"]) < 2:
            return None
        return [frame["parts"] for frame in pose["frames"]], pose["delays"]


class PlacedCharonWalkways(PlacedWaterWaves):
    frame_name = "lava"
    clip_name = "Charon lava walkways"
    prototypes = {"CMUCharonsCrucibleCatwalkAlt", "CMUCharonsCrucibleCatwalkGlassLattice",
                  "CMUCharonsCrucibleCatwalkGlassLatticeAlt"}


class PlacedShepWaves(PlacedWaterWaves):
    # Beach waves have a 2.7-second period; each glTF clip loops on its own clock.
    clip_name = "Shep beach waves"
    prototypes = {"AUEntityShepBeachEdge", "AUEntityShepBeachCorner", "AUEntityShepBeachCornerEdge"}


class PlacedRiverWaves(PlacedWaterWaves):
    clip_name = "Planet river waves"
    replace_base_frame = True
    prototypes = {"CMUOverlayWater", "CMUEntityShepDesertWaterDeep", "RMCRiverSorokyne",
                  "RMCFloorShallowWaterEntityRed", "RMCFloorShallowWaterEntityDarkRed"}

    def source_frames(self, entity, model, key):
        pose = super().source_frames(entity, model, key)
        if pose is None:
            return None
        frames, delays = pose
        tint = entity.get("spriteStateTint", model.get("referenceTint", "#FFFFFF"))
        if tint in ("#FFFFFF", "#FFFFFFFF"):
            return pose
        # Preserve the RSI ink. The portable writer applies the resolved sprite
        # tint to the texture bytes once, including the three-frame loop return.
        return [[dict(part, portableWaterTint=tint) for part in parts] for parts in frames], delays


class PlacedFog(_PlacedAnimation):
    frame_name = "smoke"
    clip_name = "Planet fog"

    def source_frames(self, entity, model, key):
        if (entity.get("prototype") not in FOG_IDS or entity.get("outdoorPresentation") != "source atmosphere"
                or entity.get("spriteState") != "smoke" or model.get("referenceRsi") != "_RMC14/Effects/fog.rsi"):
            return None
        pose = model["spriteStates"]["smoke"]
        return [frame["parts"] for frame in pose["frames"]], pose["delays"]


# CMU14 - play the saved transition once, keeping source frames and delays intact.
class PlacedResinDoor(_PlacedAnimation):
    frame_name = 'resin door'
    clip_name = 'Saved resin door transition preview'
    replace_base_frame = True
    repeat_first = False

    def source_frames(self, entity, model, key):
        if 'resinFrame' not in entity:
            return None
        from xeno_states import resin_source
        source = resin_source(entity, model)
        if not source or len(source['frames']) == 1:
            return None
        return [frame['parts'] for frame in source['frames']], source['delays']
