"""Audit placed geological terrain, vegetation, weather boundaries and generated scenery on all CMU maps."""
import argparse
from collections import Counter
import json
import re

import build_models as bm
import inventory
from planet_outdoor_appearance import FOG_IDS
from author_planet_ground import natural, count_ground, resolve_ground
from author_planet_scenery import belongs, FAMILIES, spawner_outputs
from author_planet_terrain_flora import GLB_STAGE, RESOURCES, WALLS

OUTPUT=bm.ROOT/"Tools/three_d/planet-scenery/coverage.json"
WALL_IDS={target for wall in WALLS for target in wall.prototypes}


def model_file(model):
    folder=GLB_STAGE if model["_source"].split("/")[-1].startswith("planet_") else bm.OUTPUT
    return folder/(model["id"]+".glb")


def category(uid,c,anc,source,tables=None):
    if "Area" in c or "Action" in c:
        return None
    sprite=c.get("Sprite",{})
    art=str(sprite).lower()
    if "Marker" in c:
        if "RandomDecalSpawner" in c:
            return "flora decal spawner" if "/flora/" in art else "ground decal spawner"
        if "RandomSpawner" in c or "EntityTableSpawner" in c:
            if re.search(r"tree|flora|plant|bush|rock|cactus|flower",uid,re.I):
                return "scenery spawner"
            # Timed fog markers have no scenery art of their own.
            components = c if tables is not None else {"RandomSpawner": c.get("RandomSpawner", {})}
            if FOG_IDS.intersection(spawner_outputs(uid,components,tables or {})):
                return "scenery spawner"
        return None
    if uid=="RMCPerspectiveDarkness":
        return "perspective shading"
    if sprite.get("sprite")=="_RMC14/Structures/landing_signs.rsi":
        return "landing signs"
    if uid in WALL_IDS:
        return "geological or vegetation wall"
    if "XenoWeeds" in c:
        return "hive vegetation"
    # Placed garden ornaments and memorial offerings include movable items.
    if uid in ("RMCPlanter", "RMCPlanterBox", "RMCSoilNet", "RMCHydroponicsLattice"):
        return "garden structures"
    # CMU14 - these source paths are outside the generic flora folders.
    if uid.startswith("CMUCharonsCrucibleFloraAlien"):
        return "Charon ground flora"
    if uid in ("CMUPlanterBoxPlatedDark", "CMUPlanterBoxPlatedDarkEmpty"):
        return "garden structures"
    if uid in ("CMUYautjaHumanButcheredRemains", "CMUYautjaXenoButcheredRemains"):
        return "ground remains"
    if uid in ("RMCWallPropBloodWall", "RMCWallPropBloodWallFloor", "RMCWallPropBloodWallAlt"):
        return "wall stains"
    if uid == "RMCHefaDecalBee" or (uid.startswith("CMUHunterShip") and "ObjEffectDecal" in uid):
        return "mapped floor decal"
    if uid == "RMCGlowshroom":
        return "glowshroom"
    if uid in ("RMCBouqetLily", "RMCBouqetPoppy", "FoodPoppy", "FoodSunflower", "RMCHorizonFlower",
               "RMCFlowerVase", "RMCFlowerVaseBlue"):
        return "cut flowers and vases"
    if uid in ("CrateStoneGrave", "CrateWoodenGrave"):
        return "grave"
    if uid == "Bonfire":
        return "bonfire"
    if "Item" in c and not any(belongs(uid,family) for family in FAMILIES):
        return None
    if "Fog" in c or (("FogWall" in uid or "WaterfallMist" in uid) and "Wall" in uid):
        return "atmosphere"
    if uid in ("FloorChasmEntity","FloorWaterEntity","FloorLavaEntity"):
        return "fluid or void terrain"
    if "Puddle" in c:
        return "fluid effect"
    # CMU14 - preserve saved terrain and lamp data.
    # CMU14 prior: if uid.startswith("CMUHunterShip") and re.search(r"(?:Decal.*Dirt|GroundMapSeashallow)",uid):
    if uid.startswith("CMUHunterShip") and re.search(r"GroundMapSeashallow",uid):
        return "ground art"
    if "RMCWater" in c or uid in ("CMUOverlayWater","RMCWaterCover"):
        return "water"
    if uid.startswith("Cobweb") or uid=="SpiderWeb":
        return "silk"
    if uid.startswith("CMVines") or "/vines.rsi" in art:
        return "vines"
    for family in FAMILIES:
        if belongs(uid,family):
            return family
    if "TallGrassOcclusion" in c:
        return "tall grass"
    if "TreeTappable" in c or "TreeFellable" in c or re.search(r"/(?:flora/|flora_[^/]*\.rsi|potted_plants\.rsi)",art):
        return "other botanical or mineral scenery"
    if uid in ("mineablesolarisrock","mineablesolarisrocksteel") or (
        "IconSmooth" in c and re.search(r"(?:rock|(?<![a-z])ice|fragile_rock|steelore|jungle|cave)\.rsi",art)):
        if "Window" not in uid:
            return "geological or vegetation wall"
    if re.search(r"(?:Wall(?:Rock|.*(?:Rock|Ice|Jungle|Mineable))|WallMineable)",uid) and "Sprite" in c:
        return "geological or vegetation wall"
    if "Platform" in uid and re.search(r"Rock|Sandstone",uid):
        return "rock ledge"
    return None


NATIVE={
    # CMU14 prior: "flora decal spawner":"The map marker chooses a decal on startup. The decal system owns the resulting ground art.",
    "flora decal spawner":"The server checks a randomized position against the allowed tiles before selecting any decal.",
    "ground decal spawner":"At map initialization the server chooses decals and positions on eligible tiles. First person draws the resulting live grid decals.",
    "scenery spawner":"The map marker chooses a runtime entity. The spawned prototype supplies its own appearance.",
    "atmosphere":"Fog, timed boundaries and moving mist use the source atmosphere and visibility owner.",
    "fluid effect":"The puddle system selects fill, colour, spread and lifetime from the current solution.",
    "ground art":"Source floor decals supply the mapped offset, layer tint and original coverage on the floor.",
}
SPECIAL={}
for fog_id in ("CMUFogWall45NotCF", "CMUYautjaHuntingGroundPreserveEdge", "RMCFogWallPermanent"):
    SPECIAL[fog_id] = ("First-person atmosphere uses the live smoke layers on camera-facing planes with alpha "
                       "compositing. The source entity owns lifetime, collision and sight blocking.")


def map_counts():
    from planet_outdoor_appearance import saved_flora_nodes
    counts=Counter()
    decals=Counter()
    overrides=[]
    migration_file=inventory.resource_path(bm.ROOT,"/migration.yml")
    migrations=inventory.load_yaml(migration_file.read_text(encoding="utf-8-sig"))
    for path in sorted((RESOURCES/"Maps").rglob("*.yml")):
        data=path.read_bytes()
        if re.search(rb"\bid: (?:Flowers(?:br|pv|y)|Grass[ab])\d",data):
            for component in re.finditer(rb"(?m)^    - type: (DecalGrid|DecalChunk)\r?\n((?:      [^\n]*\n)*)",data):
                content=inventory.load_yaml(component[2].decode()) or {}
                decals.update(node["id"] for node,_ in saved_flora_nodes({component[1].decode():content}))
        for group in re.split(rb"(?m)^- proto: ",data)[1:]:
            value,_,records=group.partition(b"\n")
            saved=value.decode().strip().strip('"\'')
            target=migrations.get(saved,saved)
            if target:
                total=records.count(b"\n  - uid: ")
                if target == "RMCColourableRugRed":
                    from planet_floor_rugs import select_hide
                    for record in records.split(b"\n  - uid: ")[1:]:
                        if b"Sprite" not in record:
                            continue
                        parsed = inventory.load_yaml(b"  - uid: " + record)[0]
                        sprite = next((c for c in parsed.get("components", []) if c["type"] == "Sprite"), {})
                        instance = dict(prototype=target)
                        select_hide(instance, sprite, {"CMU3DPlanetFloorRugBengalSouth"})
                        if "modelId" not in instance:
                            continue
                        overrides.append(dict(id=target, map=path.relative_to(RESOURCES).as_posix(),
                                              uid=parsed["uid"], placements=1, family="floor rugs",
                                              outcome="saved sprite override", model=instance["modelId"],
                                              reason="The saved Bengal layer and half-tile offset select the hide."))
                        total -= 1
                if target == "RMCPlanter":
                    for record in records.split(b"\n  - uid: ")[1:]:
                        if b"flamingo" not in record:
                            continue
                        parsed = inventory.load_yaml(b"  - uid: " + record)[0]
                        sprite = next((c for c in parsed.get("components", []) if c["type"] == "Sprite"), {})
                        if (sprite.get("sprite", "").removeprefix("/Textures/") !=
                                "CMU14/HunterShip/obj/structures/props/ice_colony/props.rsi" or
                                sprite.get("layers") != [{"state": "flamingo"}]):
                            continue
                        overrides.append(dict(id=target, map=path.relative_to(RESOURCES).as_posix(),
                                              uid=parsed["uid"], placements=1, family="garden structures",
                                              outcome="saved sprite override", model="CMU3DPlanetFlamingoSouth",
                                              reason="The saved Sprite selects the directional flamingo ornament. Connected clients use the live concrete planter."))
                        total -= 1
                if target=="SpiderWeb":
                    for record in records.split(b"\n  - uid: ")[1:]:
                        if re.search(rb"(?m)^      sprite: _RMC14/Effects/effects.rsi\r?$",record):
                            assert b'state: "spiderling"' in record
                            overrides.append({"id":target,"map":path.relative_to(RESOURCES).as_posix(),
                                "uid":int(record.splitlines()[0]),"placements":1,"family":"silk",
                                "outcome":"saved sprite override","model":"CMU3DPlanetSavedSpiderling",
                                "reason":"The saved effects.rsi spiderling layer is presented on the floor. Ordinary connected webs keep their source-smoothed model."})
                            total-=1
                counts[target]+=total
    return counts,overrides,decals


def random_keys(uid, components):
    """Compare the same source choices that the scene can select."""
    from planet_shep import PROTOTYPE, pairs, tree_key
    choices = components["RandomSprite"]["available"]
    if uid == PROTOTYPE:
        # Bare foliage00 belongs to its trunk. Leafy poses use the matching
        # crown, so a flattened list invents a standalone foliage00 model.
        pool = pairs(components["Sprite"], choices)
        assert pool, uid
        return {tree_key(*pair) for pair in pool}
    # Robust layer keys are strings even when a YAML scalar is numeric.
    return {(str(layer), state) for choice in choices for layer, states in choice.items() for state in states}


def additional_families(models):
    """Track adjacent scenery authored outside the botanical classification."""
    families = {}
    for model in sorted(models, key=lambda m: m["_source"]):
        name = model["_source"].rsplit("/", 1)[-1]
        if not name.startswith("planet_"):
            continue
        family = name[7:-4].replace("_", " ")
        for key in ("sourcePrototypes", "randomSpritePrototypes"):
            for uid in model.get(key, []):
                families.setdefault(uid, family)
    return families


def additional_family(uid, families):
    # Keep these source families visible even when a model is missing.
    from planet_outdoor_appearance import SALVAGE_LITTER, SALVAGE_FIXED
    if uid in SALVAGE_LITTER or uid in {owner for owner, state in SALVAGE_FIXED.values()}:
        return "salvage floor litter"
    if uid.startswith("DecorFloor"):
        return "floor litter"
    if uid in ("DecorBarrels", "SalvageSpawnerBarrels"):
        return "barrel scenery"
    if uid in ("CMShardGlass", "RMCShardIce"):
        return "shards"
    if uid.startswith("DecorSign") and "Mine" in uid:
        return "mine scenery"
    return families.get(uid)


def add_salvage_bindings(models, exact, random):
    # CMU14 - reuse the same fixed salvage aliases and body variants as the scene.
    from planet_outdoor_appearance import salvage_fixed_reference, salvage_litter_variants
    for model in models:
        if alias := salvage_fixed_reference(model):
            assert alias not in exact, alias
            exact[alias] = model
    for alias, variants in salvage_litter_variants(models).items():
        assert alias not in random, alias
        random[alias] = variants


def check_selection(uid, components, variants):
    from planet_outdoor_appearance import complete_scenery_variants
    choices = random_keys(uid, components)
    assert choices == set(variants), (uid, choices, set(variants))
    prototype = dict(id=uid, sprite=components["Sprite"],
                     randomSpriteChoices=components["RandomSprite"]["available"])
    assert complete_scenery_variants(prototype, variants.values()), uid
    return len(choices)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    counts,overrides,decals=map_counts()
    ground,files=count_ground()
    kinds,_,_=inventory.load_prototypes(bm.ROOT)
    ground,migrated=resolve_ground(ground,kinds)
    resolver=inventory.Resolver(kinds["entity"])
    exact,random={},{}
    for m in kinds["cmu3DModel"].values():
        for uid in m.get("sourcePrototypes",[]):
            assert uid not in exact,uid
            exact[uid]=m
        for uid in m.get("randomSpritePrototypes",[]):
            key=str(m["randomSpriteLayer"]),m["referenceState"]
            assert key not in random.setdefault(uid,{}),uid
            random[uid][key]=m
    models = kinds["cmu3DModel"].values()
    families = additional_families(models)
    add_salvage_bindings(models, exact, random)
    # CMU14 - distinguish inactive flora markers from live decals.
    from verify_planet_flora_markers import verify
    inactive_flora = Counter()
    for per_map in verify(bm.ROOT, kinds).values():
        for marker, report in per_map.items():
            inactive_flora[marker] += report["markers"]
    rows=[];summary=Counter();groups=Counter();unknown=[];spawned={}
    for uid,n in sorted(counts.items()):
        if not uid:
            continue
        try:
            q=resolver.resolve(uid)
        except inventory.ResolutionError:
            if re.search(r"Flora|Stalagmite|Rock|Chasm|Lava|Cactus|Bush|Grass|Waterfall",uid):
                unknown.append([uid,n])
            continue
        c=inventory.component_map(q)
        kind=category(uid,c,q["_ancestors"],q["_source"],kinds["entityTable"])
        supplemental = not kind
        if supplemental:
            kind = additional_family(uid, families)
        if not kind:
            continue
        row={"id":uid,"placements":n,"family":kind}
        # A default exact body can coexist with a runtime choice (drums and glass).
        if supplemental and (uid in random or "RandomSprite" in c):
            assert uid in random, uid
            states = check_selection(uid, c, random[uid])
            assert all(model_file(m).is_file() for m in random[uid].values()), uid
            row.update(outcome="conditional model",states=states,
                       choices=[dict(layer=k[0],state=k[1],model=m["id"]) for k,m in sorted(random[uid].items())])
        elif uid in exact:
            m=exact[uid]
            if not model_file(m).is_file():
                # Other batches publish their packaged GLBs during shared integration.
                # Verify the geometry through the same exporter without writing their files.
                assert bm.glb_bytes(bm.validate_model(m)).startswith(b"glTF"),m["id"]
            row.update(outcome="exact model",model=m["id"])
            if m.get("referenceRsi") and m.get("referenceState"):
                path=bm.resource_file(m["referenceRsi"])
                assert path and (path/(m["referenceState"]+".png")).exists(),m["id"]
        elif uid in random:
            possible=random_keys(uid,c)
            assert possible==set(random[uid]),(uid,possible,set(random[uid]))
            assert all(model_file(m).is_file() for m in random[uid].values())
            row.update(outcome="conditional model",states=len(possible))
        # CMU14 - exclude only markers proven unable to reach allowed tiles.
        elif uid in inactive_flora:
            assert inactive_flora[uid] == n and kind == "flora decal spawner"
            row.update(outcome="suppressed by tile whitelist",
                       reason="Every reachable tile falls outside the server whitelist. Map initialization deletes the marker without adding artwork.")
        elif uid in SPECIAL or kind in NATIVE:
            row.update(outcome="native presentation",reason=SPECIAL.get(uid) or NATIVE[kind])
        else:
            row.update(outcome="open")
        if kind=="scenery spawner":
            for child in spawner_outputs(uid,c,kinds["entityTable"]):
                spawned.setdefault(child,set()).add(uid)
        groups[kind]+=n
        summary[row["outcome"]]+=n
        rows.append(row)
    for row in overrides:
        model = kinds["cmu3DModel"][row["model"]]
        assert model_file(model).is_file(), row["model"]
        summary[row["outcome"]]+=row["placements"]
        groups[row["family"]]+=row["placements"]
    ts=inventory.Resolver(kinds["tile"])
    mats={m["tile"]:m for m in kinds["cmu3DTileMaterial"].values()}
    tile_rows=[]
    for uid,n in sorted(ground.items()):
        if uid not in kinds["tile"]:
            if natural(uid,{}):unknown.append([uid,n])
            continue
        tile=ts.resolve(uid)
        if natural(uid,tile):
            m=mats.get(uid)
            tile_rows.append({"id":uid,"cells":n,"material":m["id"] if m else None})
    spawn_rows=[]
    for uid,parents in sorted(spawned.items()):
        if uid in exact:
            assert model_file(exact[uid]).is_file()
            status="exact model"
        elif uid in random:
            options=random_keys(uid,inventory.component_map(resolver.resolve(uid)))
            assert options==set(random[uid])
            status="conditional model"
        elif uid in FOG_IDS and "Fog" in inventory.component_map(resolver.resolve(uid)):
            # The live entity owns smoke visibility and expiry, including after map initialization.
            status="native presentation"
        else:
            status="open"
        spawn_rows.append({"id":uid,"from":sorted(parents),"outcome":status})
    # CMU14 - preserve saved terrain and lamp data.
    # CMU14 prior: result={"mapFiles":files,"entityScope":"Placed natural and mined walls, ledges, water, flora, mineral props, silk, ground effects and their map markers.",
    result={"mapFiles":files,"entityScope":"Placed natural and mined walls, ledges, water, flora, mineral props, silk, planters, mapped decals, stains, ground effects, discarded scenery, ornaments and their map markers.",
            "placementTotals":dict(sorted(summary.items())),"familyTotals":dict(sorted(groups.items())),
            "unknownSourceIDs":unknown,"entities":rows,"spawnerOutcomes":spawn_rows,
            "savedFloraDecals":dict(sorted(decals.items())),
            "naturalGroundCells":sum(r["cells"] for r in tile_rows),
            "naturalGround":tile_rows,"migratedGround":migrated,"instanceExceptions":overrides}
    data=(json.dumps(result,indent=2)+"\n").encode()
    if args.check:
        assert OUTPUT.read_bytes()==data
    else:
        OUTPUT.parent.mkdir(parents=True,exist_ok=True);OUTPUT.write_bytes(data)
    print(files,len(rows),dict(summary),len(tile_rows),result["naturalGroundCells"],"unknown:",unknown)
    print("OPEN:",[(x["id"],x["placements"]) for x in rows if x["outcome"]=="open"])
    print("Unbound spawner outcomes:",[x["id"] for x in spawn_rows if x["outcome"]=="open"])


if __name__=="__main__":
    main()
