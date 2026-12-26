# CMU14 - verify that the scenery report follows the renderer's salvage choices.
import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planet_scenery_inventory as scenery


class SceneryCoverageTest(unittest.TestCase):
    def test_debris_bindings(self):
        rsi = "CMU14/N14content/world.rsi"
        def model(owner, state):
            return dict(id="CMU3DTest" + state, referencePrototype=owner,
                        sourcePrototypes=[owner], referenceRsi=rsi, referenceState=state)

        fixed = model("DecorFloorBrickrubble", "brickrubble")
        bags = [model(f"DecorFloorTrashbags{i}", f"trashbags_{i}") for i in range(1, 7)]
        source = "SalvageSpawnerTrashbags"
        components = dict(Sprite=dict(sprite=rsi, layers=[dict(map=["body"])]),
                          RandomSprite=dict(available=[dict(body={m["referenceState"]: "" for m in bags})]))
        exact, random = {}, {}
        scenery.add_salvage_bindings([fixed, *bags], exact, random)
        self.assertIs(exact["SalvageSpawnerRubble"], fixed)
        self.assertEqual(scenery.check_selection(source, components, random[source]), 6)
        random = {}
        scenery.add_salvage_bindings(bags[:-1], {}, random)
        with self.assertRaises(AssertionError):
            scenery.check_selection(source, components, random[source])
        random = {}
        scenery.add_salvage_bindings([*bags, bags[0]], {}, random)
        with self.assertRaises(AssertionError):
            scenery.check_selection(source, components, random[source])

    def test_saved_bengal_and_ordinary_rug(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"Maps").mkdir()
            (root/"migration.yml").write_text("{}")
            (root/"Maps/site.yml").write_text("""entities:
- proto: RMCColourableRugRed
  entities:
  - uid: 43715
    components:
    - type: Sprite
      offset: 0.5,0.5
      sprite: CMU14/HunterShip/obj/structures/props/ice_colony/Tiger_Rugs.rsi
      layers:
      - state: "Bengal"
  - uid: 43716
    components:
    - type: Sprite
      offset: 0.5,0.5
""")
            with patch.object(scenery, "RESOURCES", root), patch.object(
                    scenery.inventory, "resource_path", return_value=root/"migration.yml"):
                counts, overrides, _ = scenery.map_counts()
            self.assertEqual(counts, {"RMCColourableRugRed": 1})
            self.assertEqual([(row["uid"], row["model"]) for row in overrides],
                             [(43715, "CMU3DPlanetFloorRugBengalSouth")])

    def test_missing_and_unrelated_families(self):
        models = [dict(_source="World/planet_storage_drums.yml", sourcePrototypes=["CMUBarrelBrown"]),
                  dict(_source="World/fixtures.yml", sourcePrototypes=["Other"])]
        families = scenery.additional_families(models)
        self.assertEqual(scenery.additional_family("CMUBarrelBrown", families), "storage drums")
        self.assertEqual(scenery.additional_family("SalvageSpawnerTrashbags", {}), "salvage floor litter")
        self.assertEqual(scenery.additional_family("DecorFloorGlass1", {}), "floor litter")
        self.assertIsNone(scenery.additional_family("Other", families))
        self.assertIsNone(scenery.additional_family("SalvageSpawnerTreasureValuable", families))


if __name__ == "__main__":
    unittest.main()
