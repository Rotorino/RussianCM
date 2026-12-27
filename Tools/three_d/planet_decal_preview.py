# CMU14 - verify saved marker eligibility and preview seeded grid decals.
"""Seeded preview of the placed dirt and splatter RandomDecalSpawner profiles."""
from collections import Counter, defaultdict
import hashlib
import json
import math
import random


MARKERS = frozenset(("DecalSpawnerDirtNear", "RMCDecalSpawnerBloodSplatters",
                     "RMCDecalSpawnerOilSplatters", "RMCDecalSpawnerXenoSplatters"))


def decal_groups(records, transforms, hidden, palette, preview):
    from planet_grid_decals import indexed_decals
    from scene import decode_chunk, finite_vector

    markers = sorted(uid for uid, record in records.items()
                     if record["prototype"] in MARKERS) if preview is not None else []
    used = defaultdict(set)
    for owner, record in records.items():
        components = record["components"]
        if "DecalGrid" not in components and "DecalChunk" not in components:
            continue
        grid = components.get("ChunkEntity", {}).get("root", transforms.local(owner).get("parent")) if "DecalChunk" in components else owner
        entries = indexed_decals(components)
        if markers:
            entries = list(entries)
            for _, _, (cx, cy, index), _ in entries:
                used[grid, cx, cy].add(index)
        yield grid, entries, None

    if not markers:
        return
    seed, path = preview
    grids = {}
    # The seed is a repeatable preview choice, independent of the live server RNG.
    for uid in markers:
        record = records[uid]
        marker = record["prototype"]
        if uid in hidden or record.get("postMapInit"):
            continue
        if "RandomDecalSpawner" in record["componentTypes"] or "RandomDecalSpawner" in record.get("missingComponents", ()):
            continue
        spec = transforms.defaults.get(marker, {}).get("RandomDecalSpawner")
        if not spec or not spec.get("decals") or spec.get("randomColorList") or spec.get("snapPosition", False) is None:
            continue
        transform = transforms.local(uid)
        grid = transform.get("parent")
        if grid not in records or grid in hidden:
            continue
        grid_data = records[grid]["components"].get("MapGrid")
        if not grid_data or grid_data.get("tileSize", 1) != 1:
            continue
        if grid not in grids:
            chunks = {tuple(map(int, finite_vector(chunk["ind"]))): chunk
                      for chunk in grid_data["chunks"].values()}
            grids[grid] = (chunks, {})
        chunks, cells = grids[grid]
        size = int(grid_data.get("chunkSize", 16))
        x, y = finite_vector(transform.get("pos", "0,0"))
        rng = random.Random(hashlib.sha256(json.dumps([seed, path, uid, marker]).encode()).digest())
        counts = Counter()
        entries = []
        # RandomDecalSpawnerSystem.TrySpawn draws a uniform angle and magnitude.
        for attempt in range(spec.get("maxDecals", 1)):
            if spec.get("prob", 1) < 1 and rng.random() > spec["prob"]:
                continue
            angle = rng.random() * math.tau
            radius = rng.random() * spec.get("radius", 1)
            pos = (x + radius * math.cos(angle) - .5, y + radius * math.sin(angle) - .5)
            tile = tuple(map(math.floor, pos))
            key = tile[0] // size, tile[1] // size
            if key not in cells:
                cells[key] = {(t["x"], t["y"]): palette.get(str(t["palette"]), {}).get("prototype")
                              for t in decode_chunk(chunks[key])} if key in chunks else {}
            art = cells[key].get(tile)
            allowed = spec.get("tileWhitelist")
            if not art or art == "Space" or (art not in allowed if allowed else art in spec.get("tileBlacklist", ())):
                continue
            cap = spec.get("maxDecalsPerTile") or 0
            if cap > 0 and counts[tile] >= cap:
                continue
            counts[tile] += 1
            if spec.get("snapPosition"):
                pos = tile
            name = rng.choice(spec["decals"])
            rotation = 0
            if spec.get("randomRotation"):
                rotation = rng.randrange(3)*90 if spec.get("snapRotation") else rng.random()*360
            # A loaded server chunk allocates the lowest free server index first.
            cx, cy = tile[0] // 16, tile[1] // 16
            taken = used[grid, cx, cy]
            index = next((i for i in range(65280) if i not in taken), None)
            if index is None:
                continue
            taken.add(index)
            data = dict(id=name, angle=rotation, color=spec.get("color", "#FFFFFF"),
                        zIndex=spec.get("zIndex", 0), attempt=attempt)
            entries.append((data, pos, [cx, cy, index], None))
        if entries:
            yield grid, entries, (marker, uid, seed)
