# CMU14 - source art and placement checks for planter previews.
"""Reconstruct the upstream applebush with the original tgstation art, CC-BY-SA-3.0."""
from pathlib import Path
import yaml
from PIL import Image
from author_planet_pot_bloom import cover


def build(root):
    path = root / "Resources/Textures/Structures/Furniture/potted_plants.rsi/applebush.png"
    im = Image.open(path).convert("RGBA")
    assert im.size == (32, 32) and im.getbbox() == (6, 5, 26, 31)
    parts = []
    for name, first, end, depth in (("stalk", 5, 9, .03125), ("crown", 9, 20, .14), ("pot", 20, 31, .172)):
        pixels = {(x, y): im.getpixel((x, y)) for y in range(first, end) for x in range(32)
                  if im.getpixel((x, y))[3]}
        for index, (x, y, right, bottom, color) in enumerate(cover(pixels, weight=6)):
            assert color[3] == 255
            radius = depth + index / 1024
            parts.append(dict(label=f"{name} {index}", color="#%02X%02X%02X" % color[:3],
                              min=f"{(x-16)/32}, {-radius:.6f}, {(31-bottom)/32}",
                              max=f"{(right-16)/32}, {radius:.6f}, {(31-y)/32}"))
    assert len(parts) <= 128
    return dict(type="cmu3DModel", id="CMU3DUpstreamPottedPlant0", label="Bright shrub in marked gray planter",
                status="draft", sourcePrototypes=["PottedPlant0"], referencePrototype="PottedPlant0",
                referenceRsi="Structures/Furniture/potted_plants.rsi", referenceState="applebush",
                sourceDirections=1, placement="surface", parts=parts,
                description="Upstream tgstation applebush (CC-BY-SA-3.0) with inferred crown and ceramic depth.")


if __name__ == "__main__":
    print(yaml.safe_dump([build(Path(__file__).resolve().parents[2])], sort_keys=False))
