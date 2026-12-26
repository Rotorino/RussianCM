"""Saved count changes on the fixed phoron sprite."""
import unittest
from pathlib import Path

from author_map_phoron import MODEL
from inventory import component_map, load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class PhoronTest(unittest.TestCase):
    def test_count_and_visualizer_boundary(self):
        path = Path('Resources/Prototypes/_RMC14/Entities/Objects/Materials/Sheets/other.yml')
        entries = {p['id']: component_map(p) for p in load_yaml(path.read_bytes()) if p['type'] == 'entity'}
        model, = load_yaml(MODEL.read_bytes())
        base = entries['CMSheetPhoron']
        self.assertNotIn('CMSheetPhoron', model['sourcePrototypes'])
        for owner in model['sourcePrototypes']:
            with self.subTest(owner=owner):
                stack = {**base['Stack'], **entries[owner]['Stack']}
                defaults = dict(Sprite=base['Sprite'], Stack=stack)
                self.assertEqual(saved_pose(model, defaults, {}, normalize_tint), ('phoron', None))
                for count in (1, 17, 50):
                    self.assertEqual(saved_pose(model, defaults, dict(Stack=dict(count=count)), normalize_tint),
                                     ('phoron', None))
                for change in (dict(count=0), dict(count=51), dict(layerStates=['phoron']), dict(composite=True)):
                    self.assertIsNone(saved_pose(model, defaults, dict(Stack=change), normalize_tint)[0])
