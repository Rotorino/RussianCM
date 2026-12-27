# CMU14 - saved floor entities are separate from grid decal nodes.
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import planet_environment_inventory as environment


class EnvironmentFloorInventoryTest(unittest.TestCase):
    def test_saved_groups_and_upper_mat_bindings(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "Maps").mkdir()
            (root / "Maps/site.yml").write_text("""entities:
- proto: RMCHefaDecalBee
  entities:
  - uid: 1
- proto: CMUHunterShipPlacedObjEffectDecalDirt
  entities:
  - uid: 2
  - uid: 3
- proto: "RMCColourableRugGrey"
  entities:
  - uid: 4
  - uid: 5
- proto: RMCColourableRugRed
  entities:
  - uid: 6
- proto: RMCColourableRugBlue
  entities:
  - uid: 7
- proto: Unrelated
  entities:
  - uid: 8
""")
            (root / "planet_floor_rugs.yml").write_text("""- type: cmu3DModel
  id: CMU3DPlanetFloorRugGreySouth
  sourcePrototypes: [RMCColourableRugGrey]
- type: cmu3DModel
  id: CMU3DPlanetFloorRugGreyUpperSouth
  sourcePrototypes: []
""")
            output = root / "result.json"
            kinds = {"tile": {}, "entity": {}}
            with (patch.object(environment, "RESOURCES", root),
                  patch.object(environment, "OUTPUT", output),
                  patch.object(environment.bm, "WORLD_SOURCE", root),
                  patch.object(environment.inventory, "load_prototypes", return_value=(kinds, [], 0)),
                  patch("planet_grid_decals.source_definitions", return_value={})):
                environment.main(False)
                environment.main(True)
            result = json.loads(output.read_text())
            self.assertEqual(result["mappedFloorDecalEntities"], {
                "RMCHefaDecalBee": 1, "CMUHunterShipPlacedObjEffectDecalDirt": 2})
            self.assertEqual(result["mappedAppearances"], {
                "RMCColourableRugGrey": 2, "RMCColourableRugRed": 1, "RMCColourableRugBlue": 1})
            self.assertEqual(result["savedEntitiesByBatchBinding"]["planet_floor_rugs"]["sourcePrototypes"], 2)
            self.assertEqual(result["resolvedDecalPlacements"], 0)
