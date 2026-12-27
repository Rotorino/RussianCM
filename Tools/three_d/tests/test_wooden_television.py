# CMU14 - saved wooden television screens before network power simulation.
"""Test the source receiver override separately from live layer visibility."""
from pathlib import Path
import unittest

import yaml

from scene import normalize_tint
from sprite_states import resolve_scene_pose


class WoodenTelevisionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[3]
        path = root / "Content.CMU/Resources/ThreeD/Prototypes/World/colony_architecture_ship_televisions.yml"
        models = yaml.safe_load(path.read_bytes())
        cls.model, = (model for model in models if model["id"] == "CMU3DShipWoodTelevision")

    def setUp(self):
        self.defaults = {
            "Sprite": {
                "sprite": "Structures/Machines/computers.rsi", "noRot": True,
                "layers": [
                    {"state": "television", "map": ["computerLayerBody"]},
                    {"state": "detective_television", "map": ["computerLayerScreen"]},
                ],
            },
            "GenericVisualizer": {"visuals": {"enum.ComputerVisuals.Powered": {
                "computerLayerScreen": {True: {"visible": True, "shader": "unshaded"}, False: {"visible": False}}
            }}},
            "Computer": {},
            "ApcPowerReceiver": {"powerLoad": 50},
        }

    def pose(self, **saved):
        item = dict(id=1, prototype="ComputerTelevision", matchKind="exact", yaw=0.0)
        if resolve_scene_pose(item, self.model, self.defaults, saved, normalize_tint):
            return item["spriteState"]
        return None

    def test_unpowered_and_exempt(self):
        self.assertEqual(self.pose(), "television")
        override = {"type": "ApcPowerReceiver", "powerLoad": 0, "needsPower": False}
        self.assertEqual(self.pose(ApcPowerReceiver=override), "detective_television")
        self.assertEqual(self.pose(), "television")

    def test_unsupported_overrides(self):
        self.assertIsNone(self.pose(Sprite={"noRot": False}))
        self.assertIsNone(self.pose(Appearance={}))
        self.assertIsNone(self.pose(ApcPowerReceiver={"needsPower": "false"}))
        self.defaults["Sprite"]["layers"][1]["state"] = "television_broken"
        self.assertIsNone(self.pose())

    def test_missing_power_visualizer(self):
        self.defaults.pop("GenericVisualizer")
        self.assertIsNone(self.pose())
