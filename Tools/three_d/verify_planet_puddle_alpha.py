# CMU14 - verify the alpha of the visible puddle surface.
"""Check RGB and accumulated alpha for the three saved puddle appearances in placed GLBs."""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image

from planet_placed_glb_check import placed_meshes

FRAMES = {
    "CMU3DPlanetSavedPuddleShards": "Content.CMU/Resources/Textures/CMU14/HunterShip/effects/effects.rsi/shards.png",
    "CMU3DPlanetSavedPuddleBlood": "Content.CMU/Resources/Textures/CMU14/HunterShip/effects/blood.rsi/mfloor1.png",
    "CMU3DPlanetSavedPuddleDefault": "Resources/Textures/Fluids/puddle.rsi/splat0.png",
}


def verify(root, files):
    frames = {name: np.asarray(Image.open(root / path).convert("RGBA")) for name, path in FRAMES.items()}
    y, x = np.mgrid[:32, :32]
    # Keep rays inside their texels and off the shared diagonal of each pair of triangles.
    rays = np.column_stack(((x.ravel()+.51-16)/32, (y.ravel()+.497-16)/32))
    count = painted = 0
    for file in files:
        roots, trace = placed_meshes(file)
        # CMU14 - Shiva grate clearance
        # Index coincident Shiva grates once. The original FloorTiles depth
        # is below Puddles even when the modeled rim rises above the floor.
        grates = {tuple(n["extras"]["sourcePosition"]): n for n in roots.values()
                  if n["extras"].get("modelId") == "CMU3DInheritedStructureCMCatwalkShivaCloud"}
        for uid, node in roots.items():
            model = node["extras"].get("modelId")
            if model not in frames:
                continue
            source = frames[model].reshape(-1, 4)
            hits = []
            # CMU14 prior: _, rgba = trace(node, rays, highest=True, srgb_factors=True, fragments=hits)
            heights, rgba = trace(node, rays, highest=True, srgb_factors=True, fragments=hits)
            transmittance = np.ones(len(rays))
            for which, _, alpha in hits:
                np.multiply.at(transmittance, which, 1-alpha)
            expected = source[:, 3]/255 * (128/255)
            assert np.max(np.abs(1-transmittance-expected)) < .001, (file, uid, model)
            mask = expected > 0
            assert np.array_equal(rgba[mask, :3], source[mask, :3]), (file, uid, model)
            # CMU14 - Shiva grate clearance
            if grates and (grate := grates.get(tuple(node["extras"]["sourcePosition"]))):
                dx, dy, dz = np.subtract(node["translation"], grate["translation"])
                top, _ = trace(grate, rays + [dx, dz], highest=True)
                obscured = mask & (heights + dy <= top)
                assert not obscured.any(), (file, uid, "puddle under grate", int(obscured.sum()))
            painted += int(mask.sum())
            count += 1
    assert count, "Expected at least one saved puddle root"
    return count, painted


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    print(verify(args.checkout, args.files))
