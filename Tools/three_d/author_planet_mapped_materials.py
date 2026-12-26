"""Generate fallback colors for remaining saved terrain and deck surfaces."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

import yaml

import author_planet_ground as ground
from author_planet_terrain_flora import emit
import build_models as bm
from build_tile_materials import build_materials


def generate(root, inventory, world, output, check):
    ground.RESOURCES = root / "Content.CMU/Resources"
    counts, files = ground.count_ground()
    aliases = inventory.get("mapTileMigrations", {})
    definitions = {t["id"]: t for t in inventory["tiles"]}
    cells = Counter()
    for saved, n in counts.items():
        tile = aliases.get(saved, saved)
        if tile != "Space":
            cells[tile] += n
    existing = set()
    for path in world.glob("*.yml"):
        if path.resolve() == output.resolve():
            continue
        raw = path.read_bytes()
        if b"cmu3DTileMaterial" in raw:
            existing.update(k.decode().strip() for k in re.findall(rb"(?m)^  tile: ([^\r\n]+)", raw))
    pending = []
    for name in sorted(cells.keys() - existing):
        tile = definitions.get(name)
        if not tile or not tile.get("sprite") or "Hunter" in name or "Yautja" in name:
            continue
        pending.append(tile)
    materials, report = build_materials(root, {"tiles": pending})
    assert not report["skippedTilesWithoutSprite"]
    emit(output, yaml.safe_dump(materials, sort_keys=False, width=110).encode(), check)
    print(files, "files,", len(materials), "additional materials,", report["variantColors"],
          "variant colors,", sum(cells[p["tile"]] for p in materials), "saved cells")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=bm.ROOT / "Tools/three_d/generated/inventory.json")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generate(bm.ROOT, json.loads(args.inventory.read_bytes()), bm.WORLD_SOURCE,
             bm.WORLD_SOURCE / "planet_mapped_materials.yml", args.check)
