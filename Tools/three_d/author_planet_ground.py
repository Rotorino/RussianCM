"""Count natural ground cells and emit their source-variant materials for the native floor slab."""
import argparse
import base64
from collections import Counter
import json
import re

import numpy as np
import yaml

from author_planet_terrain_flora import RESOURCES, emit
import build_models as bm
from build_tile_materials import build_materials
import inventory

OUTPUT = bm.WORLD_SOURCE / "planet_ground_materials.yml"
# Whole camel-case tokens distinguish natural ice/stone from office, lattice and capstone.
TOKENS = {"grass","dirt","clay","mud","water","river","shore","beach","sand","sandstone","rock","basalt","mountain",
          "lava","chasm","crater","snow","ice","jungle","moss","forest","earth","ocean","swamp","soil","salt",
          "scrub","reef","ash","pebble","gravel","desert","cave","seabed","mars","asteroid","ground","silt",
          # CMU14 - preserve saved terrain and lamp data.
          # CMU14 prior: "dunes","dune","barren","volcanic","permafrost","sandrock","sandy","scorched","slush","marsh","shoreline"}
          "dunes","dune","barren","volcanic","permafrost","sandrock","sandy","scorched","slush","marsh","shoreline","shale","coast"}


def natural(uid, definition):
    tokens = set(re.findall(r"[A-Z]+(?=[A-Z][a-z]|\d|$)|[A-Z]?[a-z]+",uid))
    words = {s.lower() for s in tokens}
    if words.intersection({"astro","office","carpet","metal","stripe","striped","plating","brick","wood","roof",
                           "catwalk","grate","lattice","wall","platform","crosswalk","mohawk","decal"}):
        return False
    # CMU14 - preserve saved terrain and lamp data.
    # CMU14 prior: if words.intersection(TOKENS):
    if uid == "CMUCharonsCrucibleBrock" or words.intersection(TOKENS):
        return True
    name = str(definition.get("name","")).replace("tiles-","").lower()
    return bool(set(re.findall(r"[a-z]+",name)).intersection(TOKENS)) and "metal" not in name


def count_ground():
    totals, files = Counter(), 0
    for file in sorted((RESOURCES/"Maps").rglob("*.yml")):
        files+=1
        data=file.read_bytes()
        section=re.search(rb"(?m)^tilemap:\r?\n((?:  [^\n]*\n)*)",data)
        if not section:
            assert b"          tiles: " not in data,file
            continue
        palette={int(i):s.strip().decode().strip('"') for i,s in re.findall(rb"(?m)^  (\d+): ([^\n]*)",section[1])}
        chunks=re.findall(rb"(?m)^          tiles: ([A-Za-z0-9/+=]+)\r?\n          version: (\d+)",data)
        assert len(chunks)==data.count(b"\n          tiles: "),file
        for encoded,version in chunks:
            stride={b"6":6,b"7":7}[version]
            blob=base64.b64decode(encoded,validate=True)
            assert len(blob)%stride==0
            ids=np.ndarray((len(blob)//stride,),dtype="<i4",buffer=blob,strides=(stride,))
            unique,counts=np.unique(ids,return_counts=True)
            for i,n in zip(unique,counts):
                # A serialized index of zero can name any tile in the map palette.
                tile = palette[int(i)]
                if tile != "Space":
                    totals[tile] += int(n)
    return totals,files


def resolve_ground(counts, kinds):
    """Apply saved tile aliases before selecting materials and counting coverage."""
    totals = Counter()
    migrated = {}
    for saved, count in sorted(counts.items()):
        uid = saved
        seen = set()
        while uid not in kinds["tile"] and uid in kinds["tileAlias"]:
            if uid in seen:
                raise ValueError(f"Cyclic tile alias {saved}")
            seen.add(uid)
            uid = kinds["tileAlias"][uid]["target"]
        totals[uid] += count
        if uid != saved and (natural(saved, {}) or natural(uid, {})):
            migrated[saved] = {"target": uid, "cells": count}
    return totals, migrated


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    counts,files=count_ground()
    kinds,_,_=inventory.load_prototypes(bm.ROOT,include_art=False)
    counts,_=resolve_ground(counts,kinds)
    resolver=inventory.Resolver(kinds["tile"])
    existing={t.decode().strip() for path in bm.WORLD_SOURCE.glob("*.yml") if path!=OUTPUT
              for t in re.findall(rb"(?m)^  tile: ([^\r\n]+)",path.read_bytes())}
    tiles=[]
    for uid,count in sorted(counts.items()):
        if uid not in kinds["tile"] or uid in existing:
            continue
        tile=resolver.resolve(uid)
        if natural(uid,tile):
            tiles.append(tile)
    materials,report=build_materials(bm.ROOT,{"tiles":tiles})
    emit(OUTPUT,yaml.safe_dump(materials,sort_keys=False,width=110).encode(),args.check)
    print(f"{files} maps, {len(materials)} additional tile materials for "
          f"{sum(counts[m['tile']] for m in materials)} saved ground cells; skipped {report.get('skippedTilesWithoutSprite')}")


if __name__=="__main__":
    main()
