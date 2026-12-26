#!/usr/bin/env python3
"""Export complete CMU map configurations and standalone grids as a linked GLB library."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

import surfaces
from build_models import ROOT, WORLD_SOURCE, load_models
from export_scene import default_export_center, export_region
from inventory import build_inventory, map_sources
from scene import DEFAULT_STORAGE_CAPTURE, SceneBuilder


def write_file(path, data):
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(data)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def export_map(builder, models, variant, definition, output):
    stacked = bool(definition.get("mapsAbove") or definition.get("mapsBelow"))
    scene = builder.scene(variant, definition, all_levels=stacked)
    diagnostics = scene["diagnostics"]["levels"].values() if stacked else [scene["diagnostics"]]
    for deck in diagnostics:
        for field in ("prototypeLoadIssues", "prototypeResolutionErrors", "tileErrors", "transformErrors", "materialErrors"):
            if deck.get(field):
                raise ValueError(f"{variant} has {field}: {deck[field][0]}")
    data, report = export_region(scene, models, default_export_center(scene), whole_scene=True)
    # A failed or concurrent run can never leave an existing index pointing to partially rewritten maps.
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", Path(variant).stem).strip("-") or "map"
    stem = name + "-" + hashlib.sha256(data).hexdigest()[:20]
    write_file(output / (stem + ".glb"), data)
    write_file(output / (stem + ".json"), (json.dumps(report, indent=2) + "\n").encode())
    return (stem, len(report["exportedLevels"]), report["floorTiles"],
            report["exportedEntities"], report["omittedEntities"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", dest="maps", action="append", metavar="MAP",
                        help="Select a gameMap ID or /Maps/ resource path. Repeat to select multiple maps.")
    parser.add_argument("--inventory", type=Path, help="Reuse an existing inventory covering the selected maps.")
    # CMU14 - optional fog-only snapshots without simulating unrelated round state.
    parser.add_argument("--fog-preset", help="Apply fog wall removal for this exact game preset ID.")
    parser.add_argument("--fog-seconds", type=float, default=0., help="Elapsed fog time after initialization.")
    parser.add_argument("--scenery-seed", type=int, help="Choose reproducible appearances for supported scenery with no saved selection.")
    parser.add_argument("--round-start-storage", nargs="?", type=Path, const=DEFAULT_STORAGE_CAPTURE,
                        help="Apply storage membership observed after server map initialization.")
    parser.add_argument("--models", type=Path, default=WORLD_SOURCE,
                        help="World model and surface definitions to export, including a frozen model directory.")
    parser.add_argument("--output", type=Path, default=ROOT / "Tools/three_d/generated/map-library")
    args = parser.parse_args()
    if args.inventory:
        inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
    else:
        inventory = build_inventory(ROOT, map_ids=args.maps, all_cmu_maps=not args.maps)
    if not args.models.is_dir():
        parser.error(f"World model directory does not exist: {args.models}")
    surfaces.SOURCE = args.models
    surfaces.load_surfaces.cache_clear()
    builder = SceneBuilder(ROOT, inventory, args.models, scenery_seed=args.scenery_seed,
                           # CMU14 - apply fog preview settings.
                           # CMU14 prior: round_start_storage=args.round_start_storage)
                           round_start_storage=args.round_start_storage,
                           fog_preset=args.fog_preset, fog_seconds=args.fog_seconds)
    configs = map_sources(ROOT, builder.game_maps, args.maps, not args.maps)
    models = load_models(args.models, parsed_files=builder.model_files)
    args.output.mkdir(parents=True, exist_ok=True)
    lines = ["# CMU 3D map library", "",
             "Each GLB contains the full extent of a map and its configured decks. "
             "The reports list omitted placements by deck, source prototype and reason.", "",
             "| Map | Decks | Floor entries | Rendered placements | Omitted | Placement report |",
             "|---|---:|---:|---:|---:|---|"]
    # CMU14 - apply fog preview settings.
    if args.fog_preset is not None or args.fog_seconds:
        lines[3:3] = ["", f"Fog snapshot at {args.fog_seconds:g} seconds, preset {args.fog_preset or 'unspecified'}. "
                      "Surviving smoke loops in the export. Generated walls require a scenery seed."]
    if args.scenery_seed is not None:
        lines[3:3] = ["", f"Scenery with a fully modeled source pool and no saved selection can use preview seed {args.scenery_seed}. "
                      "Each generated choice is labeled in the GLB and counted in its placement report."]
    if args.round_start_storage is not None:
        lines[3:3] = ["", "Storage membership follows the headless server capture after map initialization. "
                      "Each deck records its source hash and the number of items stored or released."]
    for variant, definition in configs.items():
        stem, decks, floors, rendered, omitted = export_map(builder, models, variant, definition, args.output)
        label = definition.get("mapName", variant)
        if label != variant:
            label = f"{label} ({variant})"
        label = re.sub(r"([\\|\[\]])", r"\\\1", label)
        lines.append(f"| [{label}]({stem}.glb) | {decks} | {floors:,} | {rendered:,} | "
                     f"{omitted:,} | [JSON]({stem}.json) |")
        print(f"{variant}: {rendered:,} rendered, {omitted:,} omitted", flush=True)
    index = args.output / "README.md"
    write_file(index, ("\n".join(lines) + "\n").encode())
    print(f"Exported {len(configs)} maps to {index}")


if __name__ == "__main__":
    main()
