"""Verify the three legacy Solaris cells painted by multiple border chunks."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import struct

from PIL import Image

import build_models as bm
from export_scene import export_region
from planet_tile_edges import source
from scene import build_scene, read_map

SOLARIS = "Content.CMU/Resources/Maps/CMU14/Planets/Legacy/Solaris.yml"
DESERT = "/Textures/_RMC14/Tiles/planet/red_desert/"
LAYERS = (("single_edge", 180), ("double_edge", 270), ("single_edge", 270))
PASSES = {(127, -305): 3, (127, -321): 2, (127, -320): 2}


def source_frame(passes):
    image = Image.new("RGBA", (32, 32))
    for _ in range(passes):
        for name, angle in LAYERS:
            image.alpha_composite(source(bm.ROOT, DESERT + name + ".png").rotate(angle))
    return image


def verify(inventory):
    header, records = read_map(bm.ROOT / SOLARIS, inventory.get("mapPrototypeMigrations"))
    selected = {uid: r for uid, r in records.items() if {"Map", "MapGrid"}.intersection(r["components"])}
    scene = build_scene(header, selected, inventory, [])
    scene["map"]["path"] = SOLARIS
    tiles = {(t["x"], t["y"]): t for t in scene["tiles"] if t.get("edgeOnly")}
    region = dict(scene, instances=[])
    first = source_frame(1)
    for cell, passes in PASSES.items():
        tile = tiles[cell]
        spec = scene["tilePalette"][tile["palette"]]["edgeComposition"]
        assert not spec["sprite"] and len(spec["overlays"]) == 3 * passes
        expected = source_frame(passes)
        assert sum(left != right for left, right in zip(first.getdata(), expected.getdata())) == 303
        region["tiles"] = [tile]
        for whole in (False, True):
            center = [cell[0] + .5, cell[1] + .5, 0]
            raw, _ = export_region(region, [], center, 2, False, True, whole_scene=whole)
            size, = struct.unpack_from("<I", raw, 12)
            doc = json.loads(raw[20:20 + size])
            binary = raw[28 + size:]
            material, = [m for m in doc["materials"] if m["name"].startswith("Tile transition ") and not m["name"].endswith(" slab")]
            texture = doc["textures"][material["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
            view = doc["bufferViews"][doc["images"][texture["source"]]["bufferView"]]
            start = view.get("byteOffset", 0)
            actual = Image.open(BytesIO(binary[start:start + view["byteLength"]])).convert("RGBA")
            assert actual.size == expected.size and actual.tobytes() == expected.tobytes(), (cell, whole)
    print("Three Solaris borders matched both portable modes, including 909 multiply painted pixels.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    verify(json.loads(parser.parse_args().inventory.read_bytes()))
