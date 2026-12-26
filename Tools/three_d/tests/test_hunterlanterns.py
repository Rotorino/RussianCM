"""CMU14 upright Hunter Ship lantern state and support checks."""
import unittest

from author_map_hunterlanterns import MODEL, OFFSETS, TEMPLATE
from inventory import load_yaml
from placement import vector
from sprite_states import saved_pose


class StandingLanternTest(unittest.TestCase):
    def setUp(self):
        self.models = load_yaml(MODEL.read_bytes())

    def test_floor_owners_only(self):
        expected = {TEMPLATE + "SouthOffset" + suffix for suffix in OFFSETS}
        self.assertEqual(len(self.models), 7)
        self.assertEqual(expected, {m["referencePrototype"] for m in self.models})
        for m in self.models:
            self.assertEqual(m["sourcePrototypes"], [m["referencePrototype"]])
            self.assertEqual(vector(m["groundOffset"]), vector(m["sourceSpriteOffset"]))

    def test_same_silhouette_in_both_poses(self):
        for model in self.models:
            poses = model["spriteStates"]
            off, on = [poses[name]["frames"][0]["parts"] for name in ("yautja", "yautja-on")]
            self.assertEqual(off, model["parts"])
            self.assertNotEqual([p["surface"] for p in off], [p["surface"] for p in on])
            self.assertEqual([(p["min"], p["max"]) for p in off], [(p["min"], p["max"]) for p in on])
            self.assertTrue(all(p["surfaceAxis"] == "XZ" for p in off + on))
            self.assertEqual(min(vector(p["min"])[2] for p in off), 0)
            self.assertEqual(max(vector(p["max"])[2] for p in off), 21 / 32)

    def test_startup_requires_original_light_owner(self):
        for model in self.models:
            sprite = dict(sprite=model["referenceRsi"], noRot=True, enableOverrideDir=True,
                          overrideDir="South", offset=model["sourceSpriteOffset"],
                          layers=[dict(state="yautja"), dict(state="yautja-on", visible=False, map=["light"])])
            defaults = dict(Sprite=sprite, CMUStartHandheldLightOn={}, HandheldLight={}, PointLight={"enabled": True})
            self.assertEqual(saved_pose(model, defaults, {"Transform": {}}, str), ("yautja-on", None))
            self.assertIsNone(saved_pose(model, defaults, {"HandheldLight": {}}, str)[0])
            defaults.pop("CMUStartHandheldLightOn")
            self.assertIsNone(saved_pose(model, defaults, {}, str)[0])
