"""Check the mapped fog and randomized tree families against source data and the compiled client catalog."""
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

import build_models as bm
import inventory
from author_planet_terrain_flora import RESOURCES
from planet_outdoor_appearance import TREE_PROTOTYPES, MINERAL_PROTOTYPES


FOG = ("CMUFogWall45NotCF", "CMUYautjaHuntingGroundPreserveEdge", "RMCFogWallPermanent", "RMCFogWall15", "RMCFogWall25")


def main():
    kinds, _, _ = inventory.load_prototypes(bm.ROOT, include_art=False)
    resolver = inventory.Resolver(kinds["entity"])
    spawner=inventory.component_map(resolver.resolve("RMCFogSpawner15"))
    assert spawner["RandomSpawner"]["prototypes"]==["RMCFogWall15"] and spawner["RandomSpawner"]["chance"]==1
    assert spawner["Sprite"]["state"]=="fog" and "Marker" in spawner
    for target,lifetime in (("RMCFogWall15",900),("RMCFogWall25",1500)):
        assert inventory.component_map(resolver.resolve(target))["TimedDespawn"]["lifetime"]==lifetime
    parents = {}
    trees = []
    for uid in FOG + TREE_PROTOTYPES + MINERAL_PROTOTYPES:
        resolved = resolver.resolve(uid)
        for ancestor in [uid, *resolved["_ancestors"]]:
            parents[ancestor] = inventory.parent_ids(kinds["entity"][ancestor])
        components = inventory.component_map(resolved)
        sprite = components["Sprite"]
        if uid in FOG:
            assert (sprite["sprite"], sprite["state"]) == ("_RMC14/Effects/fog.rsi", "smoke")
            continue
        options, = components["RandomSprite"]["available"]
        layer, = options
        assert all(not tint for tint in options[layer].values())
        trees.append(dict(id=uid, layer=layer, states=list(options[layer]), rsi=sprite["sprite"]))

    # Include every binding that could win the catalog lookup, including ancestors.
    models = []
    for path in sorted(bm.WORLD_SOURCE.glob("*.yml")):
        source = path.read_text(encoding="utf8")
        if not any(re.search(r"(?m)^  - " + re.escape(uid) + r"\s*$", source) for uid in parents):
            continue
        for row in inventory.load_yaml(source):
            if row.get("type") != "cmu3DModel":
                continue
            refs = row.get("sourcePrototypes", []) + row.get("randomSpritePrototypes", [])
            if not any(uid in parents for uid in refs):
                continue
            models.append({key: row.get(key, []) if key.endswith("Prototypes") else row.get(key)
                           for key in ("id", "referenceRsi", "referenceState", "randomSpriteLayer",
                                       "sourcePrototypes", "randomSpritePrototypes")})
    from coverage import presentation_target
    for tree in trees:
        p = {"id":tree["id"], "sprite":{"sprite":tree["rsi"]},
             "randomSpriteChoices":[{tree["layer"]:dict.fromkeys(tree["states"])}]}
        variants = [m for m in models if tree["id"] in m["randomSpritePrototypes"]]
        target = "conditional-mineral-model" if tree["id"] in MINERAL_PROTOTYPES else "conditional-tree-model"
        assert presentation_target(p, variants) == target, tree["id"]
        assert presentation_target(p, variants[1:]) == "geometry-review"
        assert presentation_target(p, [dict(m,referenceRsi="other.rsi") for m in variants]) == "geometry-review"
    assert all(presentation_target({"id":uid}) == "sprite-atmosphere" for uid in FOG)
    with TemporaryDirectory() as folder:
        fixture = Path(folder) / "catalog.json"
        cases = [dict(id=uid, state="smoke", rsi="_RMC14/Effects/fog.rsi", expected="Fog") for uid in FOG]
        for uid, rsi, state, expected in (
            ("FloorLavaEntity","Tiles/TileEntities/liquid-lava.rsi","water0","Liquid"),
            ("FloorWaterEntity","Tiles/TileEntities/liquid-water.rsi","water7","Liquid"),
            ("FloorChasmEntity","Tiles/TileEntities/chasm.rsi","chasm_4","Chasm"),
            ("SpiderWeb","_RMC14/Effects/effects.rsi","spiderling","Spiderling"),
            ("SpiderWeb","Structures/floor_web.rsi","web_0","None"),
            ("SpiderWeb","_RMC14/Effects/effects.rsi","energynet","None"),
            ("RMCGlowshroom","_RMC14/Structures/glowshroom.rsi","glowshroomf","Glowshroom"),
            ("RMCPlanter","CMU14/HunterShip/obj/structures/props/ice_colony/props.rsi","flamingo","Flamingo"),
            ("RMCPlanter","_RMC14/Structures/Furniture/hybrisa_planter.rsi","planter","None"),
            ("PuddleBlood","Fluids/puddle.rsi","splata","GroundEffect"),
            ("CMUYautjaHumanButcheredRemains","CMU14/HunterShip/effects/blood.rsi","remains","ButcheredRemains"),
            ("CMUYautjaXenoButcheredRemains","CMU14/HunterShip/effects/blood.rsi","remainsxeno","ButcheredRemains"),
            ("RMCWallPropBloodWall","_RMC14/Structures/hybrisa_props_decals.rsi","wall_blood_1","WallStain"),
            ("RMCWallPropBloodWallAlt","_RMC14/Structures/hybrisa_props_decals.rsi","wall_blood_2","WallStain"),
            ("RMCWallPropBloodWallFloor","_RMC14/Structures/hybrisa_props_decals.rsi","wallblood_floorblood","WallStain"),
            ("CMUHunterShipObjEffectDecalHybrisaDirtDirtSouth","CMU14/HunterShip/effects/hybrisa_decals.rsi","dirt","GroundEffect"),
        ):
            cases.append(dict(id=uid,rsi=rsi,state=state,expected=expected))
        import author_planet_environment_props as props
        from author_planet_hunter_glows import MODELS as glow_models
        for model in inventory.load_yaml(glow_models.read_text()):
            cases.append(dict(id=model["referencePrototype"],rsi=model["referenceRsi"],
                              state=model["referenceState"],expected="HunterGlow"))
        from verify_planet_outdoor_viewer import low_alpha_decals
        for model,_ in low_alpha_decals(bm.load_models(props.OUTPUT)):
            if not any(c['id']==model['referencePrototype'] for c in cases):
                cases.append(dict(id=model['referencePrototype'],rsi=model['referenceRsi'],
                                  state=model['referenceState'],expected='GroundEffect'))
        fixture.write_text(json.dumps(dict(models=models, fog=FOG, trees=trees, parents=parents, sourceCases=cases)), encoding="utf8")
        script = Path(__file__).with_name("planet-scenery") / "check_live_catalog.ps1"
        subprocess.run(["pwsh", "-NoProfile", "-File", str(script), str(fixture)], check=True)

    counts = Counter()
    markers=[]
    files = sorted((RESOURCES / "Maps").rglob("*.yml"))
    for path in files:
        for group in re.split(rb"(?m)^- proto: ", path.read_bytes())[1:]:
            line, _, records = group.partition(b"\n")
            uid = line.strip().decode()
            if uid=="RMCFogSpawner15":
                markers.extend((path.stem,int(n)) for n in re.findall(rb"(?m)^  - uid: (\d+)",records))
            if uid not in FOG + TREE_PROTOTYPES + MINERAL_PROTOTYPES:
                continue
            counts[uid] += records.count(b"\n  - uid: ")
            for fields in re.findall(rb"(?m)^    - type: (?:Sprite|RandomSprite)\r?\n((?:      [^\n]*\n)*)", records):
                assert not fields.strip(), (path, uid, fields)
    rsi = bm.resource_file("_RMC14/Effects/fog.rsi")
    meta = json.loads((rsi / "meta.json").read_text())
    smoke, = meta["states"]
    assert smoke["directions"] == 4 and smoke["delays"] == [[0.3]*4]*4
    with Image.open(rsi / "smoke.png") as image:
        a = image.convert("RGBA").getchannel("A")
        print(f"Fog sheet alpha range {a.getextrema()}, {len(a.getcolors())} alpha values")
    print(f"{len(files)} maps. Saved placements {dict(sorted(counts.items()))}")
    assert sorted(markers)==[("FortMcNeilMultiZ0",7914),("FortMcNeilMultiZ0",8269)]
    print("Two saved Fort McNeil fog markers select a 900-second smoke entity at map initialization.")


if __name__ == "__main__":
    main()
