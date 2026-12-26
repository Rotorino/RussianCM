import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from planet_tile_edges import assign_material, tiles_with_edges


class MissingChunkEdgeTest(unittest.TestCase):
    def test_saved_zero_can_be_cave_floor(self):
        cave = dict(prototype="FloorCave", sprite="cave.png", edgeSpritePriority=5,
                    edgeSprites={"East": "cave-edge.png"})
        source = dict(x=15, y=0, palette=0, variant=0, rotationMirroring=0)
        for has_space in (True, False):
            with self.subTest(has_space=has_space):
                palette = {"0": cave}
                if has_space:
                    palette["5"] = dict(prototype="Space", sprite=None)
                floor, border = tiles_with_edges([source], palette)
                self.assertEqual(floor, source)
                self.assertEqual((border["x"], border["y"]), (16, 0))
                assign_material(border, palette, {})
                self.assertTrue(border["edgeOnly"])
                spec = palette[border["palette"]]["edgeComposition"]
                self.assertIsNone(spec["sprite"])
                self.assertEqual(spec["overlays"], (("cave-edge.png", 1),))
