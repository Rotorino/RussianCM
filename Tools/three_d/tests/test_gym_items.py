# CMU14 - unpowered registers and hand weights.
"""Source timing and contact checks for gym equipment."""
import unittest

from author_map_gym import MODEL, PROFILES
from inventory import load_yaml


class GymItemsTest(unittest.TestCase):
    def test_bindings_and_weight_contacts(self):
        models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        self.assertEqual(set(models), set(PROFILES))
        for owner, m in models.items():
            self.assertEqual(m['sourcePrototypes'], [owner])
            self.assertEqual(m['referenceState'], PROFILES[owner])
            feet = [p for p in m['parts'] if float(p['min'].split(',')[2])==0]
            self.assertLess(min(float(p['min'].split(',')[0]) for p in feet), -.12)
            self.assertGreater(max(float(p['max'].split(',')[0]) for p in feet), .12)
