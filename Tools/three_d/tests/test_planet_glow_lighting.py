"""Verify glowshroom floor lighting across grid boundaries, tile UVs and exported materials."""
import base64
from io import BytesIO
from types import SimpleNamespace
import unittest

import numpy as np
from PIL import Image

import build_models as bm
from export_scene import export_region
from planet_glow_lighting import contribution, light_floor_tiles
from test_models import unpack


class GlowshroomFloorTest(unittest.TestCase):
    mask = bm.ROOT / "Resources/Textures/_RMC14/Effects/LightMasks/quad_cone.png"
    sprite = "/Textures/_RMC14/Tiles/corsat/arrow_north.png"

    def scene(self, flags=0, hidden=False, enabled=True):
        transforms = {1: (0, 0, 0, 1), 2: (.25, .5, 0, 1), 3: (0, 0, 0, 3)}
        records = {2: dict(prototype="RMCGlowshroom", components={"PointLight": {"enabled": enabled}})}
        defaults = {"RMCGlowshroom": {"PointLight": dict(lightMask="ConeQuad", radius=1.25, color="#cff593")}}
        tiles = [dict(x=0, y=0, yaw=0, z=0, grid=i, palette=1, rotationMirroring=flags) for i in (1, 3)]
        palette = {"1": dict(sprite=self.sprite, allowRotationMirror=True, color="#3B382F")}
        light_floor_tiles(tiles, palette, records, defaults, SimpleNamespace(resolve=transforms.__getitem__),
                          {2} if hidden else set(), {1, 3}, self.mask)
        return dict(map={"path": "light-test.yml"}, instances=[], tiles=tiles, tilePalette=palette)

    def test_hidden_or_disabled_light_leaves_the_palette_alone(self):
        for deck in (self.scene(hidden=True), self.scene(enabled=False)):
            self.assertEqual(set(deck["tilePalette"]), {"1"})
            self.assertEqual([tile["palette"] for tile in deck["tiles"]], [1, 1])

    def test_floor_light_stays_on_its_grid_when_the_sprite_rotates_or_mirrors(self):
        yy, xx = np.indices((32, 32))
        expected = contribution((xx + .5) / 32 - .25, 1 - (yy + .5) / 32 - .5, self.mask)
        for flags in range(8):
            with self.subTest(flags=flags):
                deck = self.scene(flags)
                lit, other = deck["tiles"]
                self.assertEqual(other["palette"], 1)
                self.assertNotIn("glowshroomLight", deck["tilePalette"]["1"])
                field = deck["tilePalette"][lit["palette"]]["glowshroomLight"]
                values = np.frombuffer(base64.b64decode(field["samples"]), "<u2").reshape(32, 32)
                dose = np.rot90(values * (field["peak"] / 65535), flags % 4)
                if flags & 4:
                    dose = np.fliplr(dose)
                np.testing.assert_allclose(dose, expected, rtol=0, atol=1e-6)

    def test_glow_adds_emission_without_repainting_the_original_tile(self):
        for whole in (False, True):
            blob, _ = export_region(self.scene(5), [], [.5, .5, 0], whole_scene=whole)
            doc, binary = unpack(blob)

            def image(index):
                source = doc["textures"][index]["source"]
                view = doc["bufferViews"][doc["images"][source]["bufferView"]]
                start = view.get("byteOffset", 0)
                with Image.open(BytesIO(binary[start:start + view["byteLength"]])) as frame:
                    return frame.convert("RGBA")

            lit, = [m for m in doc["materials"] if "emissiveTexture" in m]
            self.assertGreater(max(lit["emissiveFactor"]), 0)
            emission = image(lit["emissiveTexture"]["index"])
            self.assertIsNotNone(emission.convert("RGB").getbbox())
            albedo = image(lit["pbrMetallicRoughness"]["baseColorTexture"]["index"])
            with Image.open(bm.resource_file(self.sprite.removeprefix("/Textures/"))) as original:
                self.assertEqual(albedo.tobytes(), original.convert("RGBA").tobytes())
