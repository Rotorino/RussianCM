# CMU14 - saved fixture artwork and contact validation.
"""Check shared paint, offset, current source wrappers and directional bindings."""
import unittest

from author_map_mobilecrane import ART, DIRECTIONS, MODEL, ORIGINAL, OWNER, RSI, STATE, Sources, models
from inventory import load_yaml
from placement import vector


class MobileCraneTest(unittest.TestCase):
    def test_four_profile_bindings(self):
        parent = {entry['id']:entry for entry in load_yaml(ORIGINAL.read_bytes())}
        staged = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(staged),4)
        source = Sources()
        for direction,(name,model,generated) in enumerate(zip(DIRECTIONS,staged,models())):
            original = parent['CMU3DMapVehicleCargoCraneDestroyed'+name]
            self.assertEqual(model['sourcePrototypes'],[OWNER] if not direction else [])
            self.assertEqual(model['directionalModels'],[m['id'] for m in staged])
            self.assertEqual(model['id'],generated['id'])
            self.assertEqual(model['referenceDirection'],direction)
            self.assertEqual(vector(model['sourceSpriteOffset']),vector('0.5,0.5'))
            self.assertEqual(source.frame(ART,STATE,direction).tobytes(),source.frame(RSI,STATE,direction).tobytes())
            self.assertEqual(model['parts'],model['spriteStates'][STATE]['frames'][0]['parts'])
            for before,after in zip(original['parts'],model['parts'],strict=True):
                self.assertEqual(before.get('surface'),after.get('surface'))
                for key in ('min','max'):
                    x,y,z=vector(before[key])
                    a,b,c=vector(after[key])
                    self.assertAlmostEqual(x+.5,a)
                    self.assertEqual((y,z),(b,c))
