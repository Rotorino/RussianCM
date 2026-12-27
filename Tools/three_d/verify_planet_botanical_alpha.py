"""Compare botanical GLB faces, including composited opacity, with their RSI frames."""
import argparse
import json
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

import build_models as bm
from author_planet_terrain_flora import GLB_STAGE
from placement import vector
from planet_placed_glb_check import placed_meshes


def compare_frame(file, image, parts, view):
    width, height = image.size
    skins = [part for part in parts if part.get("surface")]
    axes = {part.get("surfaceAxis", "XZ") for part in skins}
    yy, xx = np.mgrid[:height, :width]
    if axes == {"XY"}:
        rays = np.column_stack(((xx.ravel() + .5 - width/2) / 32, (yy.ravel() + .5 - height/2) / 32))
    else:
        assert axes == {"XZ"}, (file, axes)
        left, _, _, bottom = image.getbbox()
        skin_left = min(vector(part["min"])[0] for part in skins)
        rays = np.column_stack(((xx.ravel() + .5 - left) / 32 + skin_left,
                                (bottom - yy.ravel() - .5) / 32))
    roots, trace = placed_meshes(file, standalone=True, **view)
    fragments = []
    _, paint = trace(roots[None], rays, front=axes == {"XZ"}, highest=True, fragments=fragments, srgb_factors=True)

    # A ray exactly on an indexed face's diagonal intersects both triangles.
    # Merge the shared intersection before accumulating front and back opacity.
    intersections = {}
    for indices, depths, alphas in fragments:
        for pixel, depth, alpha in zip(indices, depths, alphas):
            key = pixel, round(depth, 6)
            intersections[key] = max(alpha, intersections.get(key, 0))
    transmission = np.ones(len(rays))
    for (pixel, _), alpha in intersections.items():
        transmission[pixel] *= 1 - alpha

    paint[:, 3] = np.rint(255 * (1 - transmission))
    expected = np.asarray(image).reshape(-1, 4)
    visible = (paint[:, 3] != 0) | (expected[:, 3] != 0)
    return np.count_nonzero(np.any(paint != expected, axis=1) & visible)


FAMILIES = ("trees", "shrubs", "planters", "specimens", "vases", "environment_props")
GROUND_PROPS = {"RMCGlowshroom", "RMCPlanterBox", "RMCSoilNet"}


def verify(directory, families):
    checked = 0
    differences = []
    for family in families:
        for model in yaml.safe_load((bm.WORLD_SOURCE / f"planet_{family}.yml").read_bytes()):
            if family == "environment_props" and model["referencePrototype"] not in GROUND_PROPS:
                continue
            file = directory / (model["id"] + ".glb")
            if family == "environment_props":
                data = file.read_bytes()
                document = json.loads(data[20:20 + int.from_bytes(data[12:16], "little")])
                unlit = model["referencePrototype"] == "RMCGlowshroom"
                extension = "KHR_materials_unlit"
                if ((extension in document.get("extensionsUsed", [])) != unlit or
                        any((extension in material.get("extensions", {})) != unlit for material in document["materials"])):
                    differences.append(f"{file.stem} has different lighting from its source sprite layer")
            rsi = bm.resource_file(model["referenceRsi"])
            size = json.loads((rsi / "meta.json").read_bytes())["size"]
            width, height = size["x"], size["y"]
            tint = np.array(list(bytes.fromhex(model.get("referenceTint", "#FFFFFF")[1:])[:3]), dtype=float)
            states = model.get("spriteStates", {model["referenceState"]: {"frames": [{"parts": model["parts"]}]}})
            for state, spec in states.items():
                sheet = Image.open(rsi / (state + ".png")).convert("RGBA")
                columns = sheet.width // width
                for index, frame in enumerate(spec["frames"]):
                    x, y = index % columns * width, index // columns * height
                    pixels = np.array(sheet.crop((x, y, x + width, y + height)))
                    pixels[:, :, :3] = np.rint(pixels[:, :, :3] * tint / 255).astype(np.uint8)
                    view = {}
                    if len(spec["frames"]) > 1:
                        delays = spec["delays"]
                        view = dict(animation=state, seconds=sum(delays[:index]) + delays[index] / 2)
                    elif "spriteStates" in model:
                        view = dict(scene_name=state)
                    wrong = compare_frame(file, Image.fromarray(pixels), frame["parts"], view)
                    if wrong:
                        differences.append(f"{file.stem} {state} frame {index}: {wrong} differing pixels")
                    checked += 1
    if differences:
        raise SystemExit("\n".join(differences))
    print(f"All {checked} botanical poses matched source color, silhouette and composited alpha.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--glb-dir", type=Path, default=GLB_STAGE)
    parser.add_argument("--family", nargs="+", choices=FAMILIES, default=FAMILIES)
    args = parser.parse_args()
    verify(args.glb_dir, args.family)
