"""Stock dropped pin layers and the worn-state boundary."""
import unittest
from pathlib import Path

from author_map_pins import MODEL, RSI
from inventory import component_map, load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class PinTest(unittest.TestCase):
    def test_dropped_states(self):
        source = Path('Resources/Prototypes/Entities/Clothing/Neck/pins.yml')
        entries = {e['id']: component_map(e) for e in load_yaml(source.read_bytes())}
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(models), 9)
        for model in models:
            owner, = model['sourcePrototypes']
            with self.subTest(owner=owner):
                sprite = {**entries['ClothingNeckPinBase']['Sprite'], **entries[owner]['Sprite']}
                self.assertEqual(sprite['sprite'], RSI)
                self.assertEqual(saved_pose(model, dict(Sprite=sprite), {}, normalize_tint),
                                 (sprite['state'], None))
                self.assertEqual(list(model['spriteStates']), [sprite['state']])
                self.assertTrue(model['useEntityRotation'])
                self.assertEqual(model['placement'], 'surface')
