"""Measure original edge draws and serialized decal appearances on all CMU grid files."""
import argparse
import base64
from collections import Counter
import json
import re

import numpy as np

import inventory
import build_models as bm
from author_planet_terrain_flora import RESOURCES

OUTPUT = bm.ROOT / "Tools/three_d/planet-scenery/environment.json"
CHUNK = re.compile(rb"(?m)^          ind: (-?\d+),(-?\d+)\r?\n          tiles: ([A-Za-z0-9+/=]+)\r?\n          version: ([67])")
COMPONENT = re.compile(rb"(?m)^    - type: (DecalGrid|DecalChunk|MapGrid)\r?\n((?:      [^\n]*\n)*)")
GROUP = re.compile(rb"(?m)^- proto: ([^\r\n]*)\r?$")
SAVED_UID = re.compile(rb"(?m)^  - uid: ")
DIRECTIONS = {(x,y): ("North" if y > 0 else "South" if y < 0 else "") +
                     ("East" if x > 0 else "West" if x < 0 else "")
              for x in (-1,0,1) for y in (-1,0,1) if x or y}


def edge_counts(chunks, definitions):
    counts = Counter()
    if not chunks:
        return counts
    # Work a chunk at a time so distant orphan grid regions cost no extra memory.
    side = next(iter(chunks.values())).shape[0]
    halo = np.zeros((3*side,3*side),dtype=np.int32)
    size = max(definitions,default=0)+1
    # The space outside allocated chunks has engine priority zero even when
    # the map uses its saved palette index zero for a different tile.
    priorities = np.zeros(size+1,dtype=np.int32)
    for i, (_, value) in definitions.items():
        priorities[i] = value.get("edgeSpritePriority",0)
    for (cx,cy), src in chunks.items():
        if not any(definitions[i][1].get("edgeSprites") for i in np.unique(src)):
            continue
        halo.fill(size)
        for dy in (-1,0,1):
            for dx in (-1,0,1):
                other = chunks.get((cx+dx, cy+dy))
                if other is not None:
                    y,x = (1+dy)*side,(1+dx)*side
                    halo[y:y+side,x:x+side] = other
        for (dx,dy),direction in DIRECTIONS.items():
            dst = halo[side+dy:2*side+dy,side+dx:2*side+dx]
            ids, nums = np.unique(src[priorities[src] > priorities[dst]],return_counts=True)
            for i,n in zip(ids, nums):
                uid, tile = definitions[i]
                if direction in tile.get("edgeSprites",{}):
                    counts[uid] += int(n)
        # Only cells at a missing chunk's corners can belong to more than
        # one halo. Count each source tile in this chunk once per extra pass.
        for x in (-1, 0, side-1, side):
            for y in (-1, 0, side-1, side):
                if halo[side+y,side+x] != size:
                    continue
                owners = sum((cx+u,cy+v) in chunks
                             for u in {(x-1)//side,(x+1)//side}
                             for v in {(y-1)//side,(y+1)//side})
                if owners <= 1:
                    continue
                for (dx,dy),direction in DIRECTIONS.items():
                    if not (0 <= x-dx < side and 0 <= y-dy < side):
                        continue
                    i = src[y-dy,x-dx]
                    uid,tile = definitions[i]
                    if priorities[i] > 0 and direction in (tile.get("edgeSprites") or {}):
                        counts[uid] += owners-1
    return counts


def decal_groups(kind, component):
    if kind == b"DecalGrid":
        collection = component.get("chunkCollection",{})
        version = collection.get("version",1)
        if version == 2:
            for group in collection["nodes"]:
                yield group["node"], len(group["decals"])
            return
        chunks = (g["decals"] for g in collection["nodes"]) if version == 3 else (
            c for c in collection.values() if isinstance(c,dict))
    else:
        chunk = component.get("decals",{})
        if "version" in chunk:
            assert chunk["version"] == 1
            for group in chunk["nodes"]:
                yield group["node"],len(group["decals"])
            return
        chunks = [chunk]
    for chunk in chunks:
        for item in chunk.values():
            yield item,1


def main(check):
    kinds,_,_ = inventory.load_prototypes(bm.ROOT,include_art=False)
    from planet_grid_decals import appearance, source_definitions
    decal_definitions = source_definitions(kinds)
    resolver = inventory.Resolver(kinds["tile"])
    edges,decals = Counter(),Counter()
    placed = Counter()
    floor_entities=Counter()
    wall_stains=Counter()
    puddles=Counter()
    debris_choices={}
    entity_defs=inventory.Resolver(kinds["entity"])
    # Count the source entities once per authoring file, including grouped
    # directional models. This measures bindings, independently of the
    # per-placement tests that establish current visibility and draw order.
    bindings = {}
    for file in sorted(bm.WORLD_SOURCE.glob("planet_*.yml")):
        if file.stem.endswith(("_art","_surfaces")):
            continue
        entries = inventory.load_yaml(file.read_bytes()) or []
        for field in ("sourcePrototypes","randomSpritePrototypes"):
            for source in {s for m in entries if m.get("type")=="cmu3DModel" for s in m.get(field,[])}:
                bindings.setdefault(source.encode(),[]).append((file.stem,field))
    batch_counts = {}
    flamingos=[]
    files = sorted((RESOURCES/"Maps").rglob("*.yml"))
    for path in files:
        data = path.read_bytes()
        groups = list(GROUP.finditer(data))
        for i,g in enumerate(groups):
            # CMU14 - use the scenery inventory's complete floor decal family,
            # including the non-Hunter bee. Use the same saved groups for rugs.
            prototype = g[1].strip(b"\"'").decode()
            floor_decal = prototype == "RMCHefaDecalBee" or (
                prototype.startswith("CMUHunterShip") and "ObjEffectDecal" in prototype)
            rug = prototype in ("RMCColourableRugGrey", "RMCColourableRugBlue", "RMCColourableRugRed")
            references = bindings.get(prototype.encode(), ())
            if references or floor_decal or rug:
                end = groups[i+1].start() if i+1<len(groups) else len(data)
                count = sum(1 for _ in SAVED_UID.finditer(data,g.end(),end))
                if floor_decal:
                    floor_entities[prototype] += count
                elif rug:
                    placed[prototype] += count
                for batch,field in references:
                    batch_counts.setdefault(batch,Counter())[field]+=count
        for group in re.finditer(rb"(?ms)^- proto: (Crate(?:Stone|Wooden)Grave|\w*Ancientsmallstatue\w+|CMUHunterShipPlacedObjStructurePropHunterAncientTempleSmallStatueBaseColorableSmallStatueOffset0x4|Food(?:Poppy|Sunflower)|RMCHorizonFlower|ClothingHeadHatFlowerWreath|Log|RMCShardIce|Carpet(?:Chapel|Black)?|RMCCarpet(?:Blue|Pink)[1-9]|RMCDirtBandageProp\d*|RMCPaperScrapProp|CMUHunterShipPlacedObjStructurePropIceColonyTigerRug\w+|RMCHydroponicsLattice|RMCGrave(?:Cross|stone[1-3])|DecorFloor(?:Board|Food|BookPile|Bookstack|Glass)\d+|DecorBarrels|DecorMinecart|DecorSign(?:Left|Right)Mine|SalvageSpawner(?:Barrels|Bookpile|Cardboard|Foodstuff|GlassBottles|Minecart|Pots|Rubble|Scrapwood|Trashbags|Trashbin)|RMCGlowshroom|RMCPlanterBox|RMCSoilNet|RMCPlanter|RMCFlowerVase(?:Blue)?|RMCWallPropBloodWall(?:Floor|Alt)?|PuddleBlood|PuddleSmear|PuddleVomit|CMUYautja(?:Human|Xeno)ButcheredRemains|CMUHunterShipPlacedObjEffectHunterGlowingShape\w+)\r?\n(.*?)(?=^- proto:|\Z)",data):
            uid=group[1].decode()
            instances=re.split(rb"(?m)^  - uid: ",group[2])[1:]
            if uid.startswith("RMCWallPropBloodWall"):
                wall_stains[uid]+=len(instances)
                continue
            placed[uid]+=len(instances)
            random_debris=(uid in ("DecorBarrels","RMCShardIce") or uid.startswith("SalvageSpawner")) and "RandomSprite" in inventory.component_map(entity_defs.resolve(uid))
            for record in instances:
                if random_debris:
                    match=re.search(rb"(?m)^    - type: RandomSprite\r?\n((?:      [^\n]*\n)*)",record)
                    selected=((inventory.load_yaml(match[1]) or {}).get("selected") if match else None)
                    label=json.dumps(selected,sort_keys=True) if selected else "unselected in save"
                    debris_choices.setdefault(uid,Counter())[label]+=1
                if uid.startswith("Puddle"):
                    fields=re.search(rb'(?m)^      - state: "([^"]+)"',record)
                    puddles[fields[1].decode() if fields else "default before simulation"]+=1
                if uid=="RMCPlanter" and b'      - state: "flamingo"' in record:
                    flamingos.append(dict(map=path.relative_to(RESOURCES).as_posix(),uid=int(record.splitlines()[0])))
        header = re.search(rb"(?m)^tilemap:\r?\n((?:  [^\n]*\n)*)",data)
        defs = {0:("Space",{})}
        if header:
            for index,name in inventory.load_yaml(header[1]).items():
                while name not in kinds["tile"] and name in kinds["tileAlias"]:
                    name = kinds["tileAlias"][name]["target"]
                defs[index] = (name,resolver.resolve(name) if name in kinds["tile"] else {})
        for component in COMPONENT.finditer(data):
            kind,body = component.groups()
            if kind != b"MapGrid":
                for item,n in decal_groups(kind,inventory.load_yaml(body) or {}):
                    if not re.fullmatch(r"#[\da-fA-F]{6}00",item.get("color") or ""):
                        decals[str(item["id"])] += n
                continue
            chunks = {}
            for m in CHUNK.finditer(body):
                x,y,encoded,version = m.groups()
                buffer = base64.b64decode(encoded,validate=True)
                stride = int(version)
                ids = np.ndarray((len(buffer)//stride,),dtype="<i4",buffer=buffer,strides=(stride,))
                side = int(len(ids)**.5)
                chunks[int(x),int(y)] = ids.reshape(side,side)
            assert len(chunks) == body.count(b"          tiles:"),path
            edges.update(edge_counts(chunks,defs))
    missing={uid:n for uid,n in decals.items() if uid not in decal_definitions or not appearance(bm.ROOT,decal_definitions[uid])}
    # DecalOverlay.Draw skips absent prototypes before asking SpriteSystem for frame zero.
    # An existing prototype with missing art is a different failure and needs investigation.
    native_skips={uid:n for uid,n in missing.items() if uid not in decal_definitions}
    report = dict(files=len(files), originalEdgeDraws=dict(edges.most_common()), savedNontransparentDecals=dict(decals.most_common()),
                  missingDecalArt=missing, resolvedDecalPlacements=sum(decals.values())-sum(missing.values()),
                  skippedByStockOverlay=native_skips,
                  unresolvedVisibleDecals={uid:n for uid,n in missing.items() if uid not in native_skips},
                  savedEntitiesByBatchBinding=dict(sorted(batch_counts.items())),
                  mappedAppearances=dict(sorted(placed.items())),savedFlamingos=flamingos,
                  savedDebrisSelections={uid:dict(sorted(counts.items())) for uid,counts in sorted(debris_choices.items())},
                  savedPuddleSprites=dict(sorted(puddles.items())),mappedFloorDecalEntities=dict(sorted(floor_entities.items())),
                  mappedWallBloodEntities=dict(sorted(wall_stains.items())))
    result=json.dumps(report,indent=2)+"\n"
    if check:
        assert OUTPUT.read_text(encoding="utf8")==result
    else:
        OUTPUT.write_text(result,encoding="utf8")
    print(len(files),"maps;",sum(edges.values()),"edge draws;",report["resolvedDecalPlacements"],"resolved grid decals;",
          sum(floor_entities.values()),"floor decal entities;",placed)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
