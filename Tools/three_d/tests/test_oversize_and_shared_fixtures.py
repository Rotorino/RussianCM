"""CMU14 regression checks for shared saved fixtures and edge decals."""
import math
import unittest

import build_models as bm
from inventory import load_yaml
from planet_grid_decals import decal_intersects


class FrameAndFixtureTests(unittest.TestCase):
    def test_oversize_edges(self):
        view = (-8, -8, 8, 8)
        for side in (-1, 1):
            self.assertTrue(decal_intersects(side * 13.25, 0, (352, 352), 0, view))
            self.assertFalse(decal_intersects(side * 13.5, 0, (352, 352), 0, view))
            self.assertFalse(decal_intersects(0, side * 13.75, (352, 352), 0, view))

    def test_rotated_and_cardinal(self):
        view = (-8, -8, 8, 8)
        self.assertFalse(decal_intersects(0, 9.5, (128, 64), 0, view))
        self.assertTrue(decal_intersects(0, 9.5, (128, 64), math.pi / 2, view))
        self.assertTrue(decal_intersects(0, 9.5, (128, 64), 0, view, True))

    def owners(self, suffix):
        path = bm.WORLD_SOURCE / ("colony_architecture_ship_" + suffix + ".yml")
        return {n: row for row in load_yaml(path.read_bytes())
                for n in row.get("sourcePrototypes", [])}

    def test_objectives_console(self):
        models = self.owners("operations")
        row = models["ComputerObjectivesWeYu"]
        self.assertIs(row, models["RMCGroundsideOperationsConsole"])
        self.assertEqual(len(row["directionalModels"]), 4)

    def test_body_bag_crate(self):
        models = self.owners("crates")
        row = models["RMCCrateMedicalBodyBag"]
        self.assertIs(row, models["RMCCrateMedical"])
        self.assertEqual(set(row["spriteStates"]), {"open", "closed"})

    def test_shared_cabinet_art(self):
        crates = self.owners("crates")
        for owner in ("RMCCrateMedicalPill", "RMCCrateMedicalFirstAid"):
            self.assertIs(crates[owner], crates["RMCCrateMedical"])
        vendors = self.owners("vendors")
        for owner in ("CMVendorScience", "CMVendorRobotics"):
            self.assertIs(vendors[owner], vendors["CMVendorCircuits"])
            self.assertEqual(set(vendors[owner]["spriteStates"]), {"off", "normal-unshaded"})
