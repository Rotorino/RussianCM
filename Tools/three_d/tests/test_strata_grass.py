"""Exercise the saved Bosenmori grass masks against the original eight-direction sheet."""
import unittest
from copy import deepcopy
from types import SimpleNamespace

from PIL import Image, ImageChops

import build_models as bm
from inventory import load_yaml
from planet_outdoor_appearance import STRATA_PREFIX, resolve_strata_pairs


class StrataGrassTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m["id"]: m for m in load_yaml((bm.WORLD_SOURCE / "planet_strata_grass.yml").read_bytes())}
        cls.art = {a["id"]: bm.ROOT / "Content.CMU/Resources" / a["texture"].lstrip("/")
                   for a in load_yaml((bm.WORLD_SOURCE / "planet_strata_grass_art.yml").read_bytes())}

    def pair(self, below, above):
        return [dict(id=uid, position=[3.5, 2.5, 0], prototype="RMCGrassa1", modelId=STRATA_PREFIX + name)
                for uid, name in ((72, above), (26, below))]

    def test_shared_texels_match_source_order_with_distinct_pick_ids(self):
        # The list deliberately arrives in reverse order. Equal depth uses the saved UID.
        grid = SimpleNamespace(local=lambda uid: {"parent": 1})
        for low, high, directions in (("SouthWest", "SouthEast", (5, 4)), ("NorthEast", "NorthWest", (6, 7))):
            with self.subTest(low=low, high=high):
                pair = self.pair(low, high)
                resolve_strata_pairs(pair, grid, self.models)
                self.assertEqual([e["id"] for e in pair], [72, 26])
                self.assertEqual([e["modelId"] for e in pair],
                                 [STRATA_PREFIX + high + "Over" + low, STRATA_PREFIX + low + "Under" + high])
                expected = Image.new("RGBA", (32, 32))
                actual = Image.new("RGBA", (32, 32))
                with Image.open(bm.resource_file("CMU14/Bosenmori/Exact/30b427e768d578cdff0f.rsi") / "source.png") as sheet:
                    for i in directions:
                        expected.alpha_composite(sheet.convert("RGBA").crop((32*i, 0, 32*i + 32, 32)))
                for item in pair:
                    self.assertEqual(item["candidateModelIds"], [item["modelId"]])
                    pixels = 0
                    for part in self.models[item["modelId"]]["parts"]:
                        with Image.open(self.art[part["surface"]]) as source:
                            frame = source.convert("RGBA")
                        opacity = int(part["color"][-2:], 16)
                        alpha = frame.getchannel("A").point(lambda a: round(a * opacity / 255))
                        self.assertIsNone(ImageChops.multiply(actual.getchannel("A"), alpha).getbbox())
                        pixels += sum(alpha.histogram()[1:])
                        frame.putalpha(alpha)
                        actual.alpha_composite(frame)
                    self.assertGreater(pixels, 0)
                self.assertEqual(actual.tobytes(), expected.tobytes())

    def test_leave_other_grids_states_and_incomplete_libraries_unchanged(self):
        for case in ("absent", "other grid", "other deck", "unexpected pair", "three layers", "other prototype"):
            with self.subTest(case=case):
                pair = self.pair("SouthWest", "SouthEast")
                library = self.models.copy()
                if case == "absent":
                    del library[STRATA_PREFIX + "SouthWestUnderSouthEast"]
                if case == "other deck":
                    pair[0]["position"][2] = -1
                if case == "unexpected pair":
                    pair[0]["modelId"] = STRATA_PREFIX + "West"
                if case == "three layers":
                    pair.append(dict(pair[0], id=81))
                if case == "other prototype":
                    pair[0]["prototype"] = "RMCGrass"
                grid = SimpleNamespace(local=lambda uid: {"parent": uid if case == "other grid" else 1})
                before = deepcopy(pair)
                resolve_strata_pairs(pair, grid, library)
                self.assertEqual(pair, before)
