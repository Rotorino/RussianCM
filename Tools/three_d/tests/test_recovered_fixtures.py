"""Regression checks for the saved requisition cabinets, booths and cart."""
from pathlib import Path
import unittest

import yaml

WORLD = Path(__file__).resolve().parents[3] / "Content.CMU/Resources/ThreeD/Prototypes/World"


def entries(name):
    return yaml.safe_load((WORLD / (name + ".yml")).read_bytes())


class RecoveredFixturesTest(unittest.TestCase):
    def test_requisition_aliases_keep_original_poses(self):
        cabinet, = [row for row in entries("colony_architecture_colmartech_gear")
                    if row["id"] == "CMU3DShipColMarTechRequisitionsAmmo"]
        self.assertEqual(cabinet["referencePrototype"], "ColMarTechMunitions")
        self.assertEqual(cabinet["sourcePrototypes"],
                         ["AU14NSPAequipmentvendor", "AU14PaPequipmentvendor", "ColMarTechMunitions"])
        self.assertEqual(set(cabinet["spriteStates"]), {"off", "base"})
        self.assertTrue(cabinet["useEntityRotation"])

    def test_recovered_wreck_states_and_surfaces(self):
        models = entries("cmu_recovered_phoneboxes") + entries("cmu_recovered_janicart")
        states = {"RMCPhoneboxBroken": "phonebox_off_broken",
                  "RMCPhoneboxBrokenBloody": "phonebox_bloody_off_broken",
                  "RMCJanitorialCartWreck": "cart"}
        self.assertEqual({m["referencePrototype"]: m["referenceState"] for m in models}, states)
        textures = entries("cmu_recovered_phoneboxes_surfaces") + entries("cmu_recovered_janicart_surfaces")
        self.assertEqual({r["id"] for r in textures},
                         {p["surface"] for m in models for p in m["parts"] if "surface" in p})
        for model in models:
            self.assertFalse(model["useEntityRotation"])
            self.assertEqual(model["sourcePrototypes"], [model["referencePrototype"]])
            self.assertEqual(min(float(part["min"].split(",")[2]) for part in model["parts"]), 0)
