"""Source-owned outdoor appearances shared by authoring and offline map composition."""
from layout import corner_parts

FOG_IDS = {"CMUFogWall45NotCF", "CMUYautjaHuntingGroundPreserveEdge", "RMCFogWallPermanent",
           "CMUFogWallLamentWaterfallMist", "CMUFogWall_distress_inverted30min", "RMCFogWall15", "RMCFogWall25"}
SPIDERLING = "CMU3DPlanetSavedSpiderling"
FOG_MODEL = "CMU3DPlanetSmokeSouth"
STALKY_BUSH_STATES = {
    "bushh1": "CMU3DStalkyBush01",
    "bushi1": "CMU3DRMCBushi1",
    "bushj1": "CMU3DPlanetFernyBush01",
    "bushl1": "CMU3DPlanetRMCBushl1",
}
FLORA_DECALS = {prefix + str(i) for prefix, count in (("Flowersbr", 3), ("Flowerspv", 3),
               ("Flowersy", 4), ("Grassa", 5), ("Grassb", 5)) for i in range(1, count + 1)}


def saved_flora_nodes(components, allowed=FLORA_DECALS):
    from planet_grid_decals import indexed_decals
    for data,pos,_,_ in indexed_decals(components):
        if allowed is None or str(data["id"]) in allowed:
            yield data,pos


VINE_PROTOTYPES = ("CMVinesHeavy", "CMVinesLight")


def pinned_vine(prototype, override, saved):
    """Bosenmori supplies matching sprite art and a one-option RandomSprite layer."""
    if prototype not in VINE_PROTOTYPES or not override or "selected" in saved:
        return None
    if set(override) - {"type", "sprite", "state"} or set(saved) - {"type", "available"}:
        return None
    state = override.get("state")
    if not state or override.get("sprite") != "_RMC14/Objects/vines.rsi":
        return None
    if saved.get("available") not in ([{0:{state:""}}], [{"0":{state:""}}]):
        return None
    return {"0":(state,None)}


MINERAL_PROTOTYPES = ("FloraGreyStalagmite", "FloraRockSolid")
# CMU14 - match the source appearance and saved marker selection.
# CMU14 prior: TREE_PROTOTYPES = ("CMUFloraTree","CMUFloraTreeLarge","FloraTree","FloraTreeLarge","FloraTreeConifer","FloraTreeSnow")
# CMU14 - the weighted tree table can choose ShadowTree.
TREE_PROTOTYPES = ("ShadowTree","CMUFloraTree","CMUFloraTreeLarge","FloraTree","FloraTreeLarge","FloraTreeConifer","FloraTreeSnow")
SALVAGE_LITTER = {
    "SalvageSpawnerBookpile":("DecorFloorBookPile","bookpile_"),
    "SalvageSpawnerFoodstuff":("DecorFloorFood","foodstuff_"),
    "SalvageSpawnerGlassBottles":("DecorFloorGlass","glass_"),
    "SalvageSpawnerTrashbags":("DecorFloorTrashbags","trashbags_"),
}
SALVAGE_LITTER_SOURCES = {
    base + str(i): (prototype, prefix + str(i))
    for prototype, (base, prefix) in SALVAGE_LITTER.items() for i in range(1, 7)
}
SALVAGE_FIXED = {
    "DecorFloorBrickrubble":("SalvageSpawnerRubble","brickrubble"),
    "DecorFloorCardboard":("SalvageSpawnerCardboard","cardboard"),
    "DecorFloorScrapwood":("SalvageSpawnerScrapwood","woodscrap"),
}


def salvage_fixed_reference(model):
    source=model.get("referencePrototype")
    binding=SALVAGE_FIXED.get(source)
    if (binding and source in model.get("sourcePrototypes",[]) and model.get("referenceState")==binding[1] and
            (model.get("referenceRsi") or "").removeprefix("/Textures/")=="CMU14/N14content/world.rsi"):
        return binding[0]


def salvage_litter_reference(model):
    source = model.get("referencePrototype")
    binding = SALVAGE_LITTER_SOURCES.get(source)
    if (binding and source in model.get("sourcePrototypes", ()) and model.get("referenceState") == binding[1]
            and (model.get("referenceRsi") or "").removeprefix("/Textures/") == "CMU14/N14content/world.rsi"):
        return binding[0]


def salvage_litter_variants(models):
    """Reuse exact floor-debris models for the salvage entity's selected body."""
    from collections import defaultdict
    sources=defaultdict(list)
    for model in models:
        if prototype := salvage_litter_reference(model):
            sources[prototype, model["referenceState"]].append(model)
    variants = {prototype: {} for prototype in SALVAGE_LITTER}
    for (prototype, state), matches in sources.items():
        if len(matches) == 1:
            variants[prototype]["body", state] = matches[0]
    return variants


def complete_scenery_variants(prototype, models):
    # CMU14 - Charon's occupied bay has two possible prints on its bag layer.
    if prototype['id'] == 'CMUCharonsCrucibleJoeStorageSpawnerSurvivorLasalle':
        sheet = 'CMU14/Structures/WorkingJoe/working_joe_storage.rsi'
        first = 'working_joe_storage_bluebag1_alt'
        choices = {first: 'CMU3DJoeStorageBluebag1', 'working_joe_storage_bluebag2_alt': 'CMU3DJoeStorageBluebag2'}
        sprite = dict(type='Sprite', state=first, layers=[dict(state=first, map=['bag'])],
                      sprite=sheet, drawdepth='Overdoors', offset='0,0.25', noRot=True)
        entries = list(models)
        return (prototype.get('sprite') == sprite and
                prototype.get('randomSpriteChoices') == [{'bag': dict.fromkeys(choices, '')}] and
                len(entries) == len(choices) and
                {m.get('referenceState'): m.get('id') for m in entries} == choices and
                all(m.get('randomSpriteLayer') == 'bag' and m.get('referenceRsi') == sheet and
                    m.get('sourceDirections') == 4 and m.get('randomSpritePrototypes') == [prototype['id']]
                    for m in entries))
    if prototype['id'] == 'CMUShepTreeLarge':
        from planet_shep import weighted_pool, tree_key
        entries = list(models)
        index = {(m.get('randomSpriteLayer'),m.get('referenceState')):m for m in entries}
        pool = weighted_pool(prototype.get('sprite'),prototype.get('randomSpriteChoices'),index)
        return bool(pool) and len(entries) == len(index) and set(index) == {tree_key(*pair) for pair in pool}
    if prototype["id"] == "FoodEgg":
        # Never substitute the default cream layer for a missing random choice.
        # A deterministic offline preview needs both possible stock shells.
        layer = "enum.DamageStateVisualLayers.Base"
        sprite = prototype.get("sprite") or {}
        sheet = "Objects/Consumable/Food/egg.rsi"
        if (prototype.get("randomSpriteChoices") != [{layer: {"icon": "", "white": ""}}]
                or not isinstance(sprite, dict)
                or sprite.get("layers") != [{"state": "icon", "map": [layer]}]
                or sprite.get("sprite") not in (sheet, "/Textures/" + sheet)):
            return False
        entries = list(models)
        return (len(entries) == 2 and {m.get("referenceState") for m in entries} == {"icon", "white"}
                and all(m.get("referencePrototype") == "FoodEgg" and m.get("randomSpriteLayer") == layer
                        and m.get("referenceRsi") in (sheet, "/Textures/" + sheet) for m in entries))
    litter = prototype["id"] in SALVAGE_LITTER
    if not litter and prototype["id"] not in TREE_PROTOTYPES + MINERAL_PROTOTYPES + VINE_PROTOTYPES + ("RMCShardIce","CMShardGlass","SalvageSpawnerPots","SalvageSpawnerTrashbin","DecorBarrels","SalvageSpawnerBarrels"):
        return False
    choices = prototype.get("randomSpriteChoices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict) or len(choices[0]) != 1:
        return False
    layer, states = next(iter(choices[0].items()))
    if prototype["id"] in VINE_PROTOTYPES and layer == 0:
        layer = "0"
    if not isinstance(states,dict) or not states or any(states.values()):
        return False
    source = (prototype.get("sprite") or {}).get("sprite")
    if litter:
        layers = (prototype.get("sprite") or {}).get("layers")
        if (layer != "body" or len(states) != 6 or not isinstance(layers, list) or len(layers) != 1
                or not isinstance(layers[0], dict) or layers[0].get("map") != ["body"]):
            return False
        source = layers[0].get("sprite", source)
    if prototype["id"] in ("RMCShardIce", "CMShardGlass"):
        layers = (prototype.get("sprite") or {}).get("layers", [])
        if len(layers) != 1 or layers[0].get("map") != [layer]:
            return False
        source = layers[0].get("sprite", source)
    if not isinstance(source, str) or not source:
        return False
    source = source.removeprefix("/Textures/")
    actual = []
    for model in models:
        if (model.get("referenceRsi") or "").removeprefix("/Textures/") != source:
            return False
        if litter and salvage_litter_reference(model) != prototype["id"]:
            return False
        actual.append(("body" if litter else model.get("randomSpriteLayer"), model.get("referenceState")))
    return len(actual) == len(states) and set(actual) == {(layer,state) for state in states}


def liquid_frames(model, mask):
    return [corner_parts({**model, "cornerSurfaces": surfaces}, mask)
            for surfaces in [model["cornerSurfaces"], *model["liquidCornerFrames"]]]


def liquid_document(model, build_document):
    from sprite_states import model_document
    frames = [dict(parts=parts) for parts in liquid_frames(model, 0)]
    state = model["referenceState"]
    pose = {**model, "sourceSpriteOffset": [0,0], "spriteStates": {state: dict(frames=frames, delays=model["liquidFrameDelays"])}}
    return model_document(pose, build_document)


def uses_runtime_glass_size(prototype, sprite):
    """Bosenmori's unkeyed editor layers do not replace the stock client's random shard layer."""
    if prototype != "CMShardGlass" or not sprite or sprite.keys() - {"type", "sprite", "layers", "offset"}:
        return False
    source = sprite.get("sprite")
    return ((source == "_RMC14/Objects/Materials/shards.rsi" and sprite.get("layers") == [{"state": "bonechips"}])
            or (source == "CMU14/HunterShip/obj/items/Marine_Research.rsi" and sprite.get("layers") == [{"state": "claw"}]))


STRATA_PREFIX = "CMU3DPlanetSavedStrataGrass"
STRATA_PAIRS = (("SouthWest", "SouthEast"), ("NorthEast", "NorthWest"))


def resolve_strata_pairs(instances, transforms, library):
    """Split coincident saved edges into disjoint paint while retaining both pick IDs."""
    cells = {}
    for item in instances:
        if item["prototype"] == "RMCGrassa1" and (item.get("modelId") or "").startswith(STRATA_PREFIX):
            parent = transforms.local(item["id"]).get("parent")
            cells.setdefault((parent, tuple(item["position"])), []).append(item)
    for group in cells.values():
        if len(group) != 2:
            continue
        # These saved overlays share bounds, depth and render order.
        lower, upper = sorted(group, key=lambda item: item["id"])
        pair = tuple(item["modelId"].removeprefix(STRATA_PREFIX) for item in (lower, upper))
        if pair not in STRATA_PAIRS:
            continue
        below, above = pair
        targets = (STRATA_PREFIX + below + "Under" + above, STRATA_PREFIX + above + "Over" + below)
        if all(target in library for target in targets):
            for item, target in zip((lower, upper), targets):
                item.update(modelId=target, candidateModelIds=[target], modelStatus=library[target]["status"])


def saved_outdoor_pose(instance, sprite, library):
    uid = instance["prototype"]
    if (uid == "RMCGrassa1" and set(sprite) <= {"type", "sprite", "layers"}
            and sprite.get("sprite") == "CMU14/Bosenmori/Exact/30b427e768d578cdff0f.rsi"
            and sprite.get("layers") == [{"state": "source"}]):
        target = "CMU3DPlanetSavedStrataGrassSouth"
        if target in library:
            instance.update(modelId=target, modelStatus=library[target]["status"], candidateModelIds=[target],
                            matchedPrototype=uid, matchKind="exact", referenceState="source",
                            outdoorPresentation="mapped floor decal")
        else:
            instance.update(modelId=None, modelStatus=None, matchKind="unmapped", candidateModelIds=[],
                            unsupportedState="Saved Strata grass overlay is missing from the model library")
        return
    if uid == "StalkyBush01" and "state" in sprite:
        state = sprite["state"]
        target = STALKY_BUSH_STATES.get(state) if isinstance(state, str) else None
        model = library.get(target)
        if (set(sprite) <= {"type", "state"} and model and model.get("referenceState") == state
                and model.get("referenceRsi") == "Decals/Flora/flora_bushes.rsi"):
            instance.update(modelId=target, modelStatus=model["status"], candidateModelIds=[target],
                            matchedPrototype=uid, matchKind="exact", referenceState=state)
        else:
            instance.update(modelId=None, modelStatus=None, matchKind="unmapped", candidateModelIds=[],
                            unsupportedState="Stalky bush sprite has no matching source pose")
        return
    if uid=="RMCHydroponicsLattice" and not sprite and instance.get("modelId")=="CMU3DPlanetHydroponicsLattice":
        instance["outdoorPresentation"]="floating root lattice"
        return
    if uid.startswith("CMUHunterShipPlacedObjEffectHunterGlowingShape"):
        if not sprite and instance.get("modelId") == "CMU3DPlanet"+uid:
            instance["outdoorPresentation"] = "unshaded Hunter glow"
        return
    if uid in ("CMUYautjaHumanButcheredRemains","CMUYautjaXenoButcheredRemains"):
        if not sprite and instance.get("modelId") == "CMU3DPlanet"+uid:
            instance["outdoorPresentation"] = "mapped floor decal"
        return
    if uid in ("RMCWallPropGraffitiTwo", "RMCWallPropGraffitiThree", "RMCWallPropGraffitiFour",
               "RMCWallPropGraffitiFive", "RMCWallPropGraffitiSeven", "RMCWallPropDeadPilot"):
        if not sprite and instance.get("modelId") == "CMU3DPlanet"+uid:
            instance["outdoorPresentation"] = "saved wall artwork"
        return
    if uid in ("RMCWallPropBloodWall", "RMCWallPropBloodWallAlt", "RMCWallPropBloodWallFloor"):
        if not sprite and library.get(instance.get("modelId"), {}).get("referencePrototype") == uid:
            instance["outdoorPresentation"] = "saved blood stain"
        return
    if uid.startswith("CMUHunterShip") and "ObjEffectDecal" in uid and instance.get("modelId") == "CMU3DPlanet"+uid:
        instance.update(outdoorPresentation="mapped floor decal",renderYaw=0)
        return
    if uid in ("PuddleSmear","PuddleBlood","PuddleVomit"):
        layers=sprite.get("layers")
        rsi=sprite.get("sprite","").removeprefix("/Textures/")
        target=None
        if not sprite:
            target="CMU3DPlanetSavedPuddleDefault"
        elif rsi=="CMU14/HunterShip/effects/effects.rsi" and layers==[{"state":"shards"}]:
            target="CMU3DPlanetSavedPuddleShards"
        elif rsi=="CMU14/HunterShip/effects/blood.rsi" and layers==[{"state":"mfloor1"}]:
            target="CMU3DPlanetSavedPuddleBlood"
        if target in library:
            instance.update(modelId=target,modelStatus=library[target]["status"],matchedPrototype=uid,
                            matchKind="exact",outdoorPresentation="saved puddle sprite")
        return
    if uid == "RMCGlowshroom" and instance.get("modelId") == "CMU3DPlanetRMCGlowshroom":
        instance["outdoorPresentation"] = "unshaded mushroom caps"
        return
    if (uid == "RMCPlanter" and sprite.get("sprite","").removeprefix("/Textures/") ==
            "CMU14/HunterShip/obj/structures/props/ice_colony/props.rsi" and
            sprite.get("layers") == [{"state":"flamingo"}]):
        target = "CMU3DPlanetFlamingoSouth"
        if target in library:
            x,y = map(float,sprite.get("offset","0,0.5").split(","))
            instance.update(modelId=target,modelStatus=library[target]["status"],matchKind="exact",
                            matchedPrototype=uid, outdoorPresentation="saved garden flamingo",sourceOffset=[x,y])
        return
    if uid == "FloorChasmEntity" and instance.get("modelId") == "CMU3DPlanetChasm":
        instance["outdoorPresentation"] = "chasm surface"
        return
    if uid in FOG_IDS:
        target = FOG_MODEL
    elif (uid == "SpiderWeb" and sprite.get("sprite", "").removeprefix("/Textures/") == "_RMC14/Effects/effects.rsi"
          and sprite.get("layers") == [{"state": "spiderling"}]):
        target = SPIDERLING
    else:
        return
    if target in library:
        instance.update(modelId=target, modelStatus=library[target].get("status", "draft"),
                        matchKind="exact", matchedPrototype=uid,
                        outdoorPresentation="source atmosphere" if uid in FOG_IDS else "saved sprite layer")
