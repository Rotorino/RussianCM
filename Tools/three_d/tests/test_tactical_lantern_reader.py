"""CMU14. Exercise the production streaming map reader before selecting the saved lantern pose."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import scene


class TacticalLanternReaderTest(unittest.TestCase):
    def test_switch_and_point_light_survive_in_either_order(self):
        point = "    - type: PointLight\n      enabled: true\n"
        switch = "    - type: HandheldLight\n      activated: true\n"
        header = "meta:\n  format: 7\nentities:\n- proto: CMUFlashlightLanternTactical\n  entities:\n"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'light.yml'
            for pair in (point + switch, switch + point):
                with self.subTest(first=pair.splitlines()[0]):
                    path.write_text(header + "  - uid: 7\n" + pair + "  - uid: 8\n" + switch, encoding='utf8')
                    _, records = scene.read_map(path)
                    self.assertIs(records[7]['components']['HandheldLight']['activated'], True)
                    self.assertIs(records[7]['components']['PointLight']['enabled'], True)
                    self.assertNotIn('PointLight', records[8]['components'])


if __name__ == '__main__':
    unittest.main()
