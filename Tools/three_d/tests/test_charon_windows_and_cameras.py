"""CMU14 wall camera state and tinted edge pane ownership."""
from copy import deepcopy
import unittest
import build_models as bm
from inventory import component_map, load_yaml
from placement import vector
from ship_camera_states import select, SWEEP, FIXED


class CharonVisualTests(unittest.TestCase):
    def test_windows_preserve_edge_and_tint(self):
        rows = load_yaml((bm.WORLD_SOURCE / "cmu_map_charon_panes.yml").read_bytes())
        self.assertEqual(len(rows), 2)
        for model, tint in zip(rows, ["#718184", "#FF6548"]):
            self.assertEqual(model["bakedSpriteTint"], tint)
            self.assertEqual(model["referenceTint"], tint)
            self.assertEqual(model["referenceState"], "rwindow")
            self.assertTrue(model["useEntityRotation"])
            glazing, sill = model["parts"]
            self.assertEqual(glazing["color"], tint + "A0")
            self.assertEqual(sill["color"], tint)
            self.assertEqual(vector(sill["min"])[1], -.49)
            self.assertEqual(vector(sill["max"])[1], -.38)
            self.assertEqual(vector(sill["max"])[2], vector(glazing["min"])[2])

    def test_wallmount_sources_have_both_poses(self):
        camera = bm.ROOT / "Content.CMU/Resources/Prototypes/CMU14/Entities/Structures/Walls/surveillance_camera.yml"
        definitions = {r["id"]: r for r in load_yaml(camera.read_bytes()) if r.get("type") == "entity"}
        library = {m["id"]: m for m in load_yaml((bm.WORLD_SOURCE / "cmu_map_surveillance_camera.yml").read_bytes())}
        self.assertEqual(len(library[SWEEP]["directionalModels"]), 4)
        self.assertEqual(len(library[FIXED]["directionalModels"]), 8)
        for name in ["CMUSurveillanceCameraColonyCMBWallmount", "CMUSurveillanceCameraColonyWEYUWallmount"]:
            self.assertIn(name, library[SWEEP]["sourcePrototypes"])
            source = deepcopy(component_map(definitions[name]))
            self.assertTrue(source["Sprite"]["layers"][0]["cycle"])
            self.assertEqual(source["Sprite"]["offset"], "0,0")
            for state, selected in [("camera", SWEEP), ("camera1", FIXED), ("other", None)]:
                source["Sprite"]["layers"][0]["state"] = state
                self.assertEqual(select(dict(matchKind="exact"), source, dict(components={}), library), selected)
            source["Sprite"]["layers"][0]["state"] = "camera"
            self.assertIsNone(select(dict(matchKind="inherited"), source, dict(components={}), library))
            self.assertIsNone(select(dict(matchKind="exact"), source, dict(components={"SurveillanceCameraVisuals": {}}), library))

    def test_camera_geometry_does_not_rebind_colony_parents(self):
        library = load_yaml((bm.WORLD_SOURCE / "cmu_map_surveillance_camera.yml").read_bytes())
        owners = [n for m in library for n in m.get("sourcePrototypes", [])]
        self.assertCountEqual(owners, ["RMCSurveillanceCameraAlmayer", "CMUSurveillanceCameraBush",
                                       "CMUSurveillanceCameraColonyCMBWallmount",
                                       "CMUSurveillanceCameraColonyWEYUWallmount"])
        for model in library:
            self.assertEqual(model["referenceRsi"], "_RMC14/Structures/Wallmounts/camera.rsi")
