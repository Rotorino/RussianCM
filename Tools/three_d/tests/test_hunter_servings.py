"""Hunter Ship food, serving trays and tableware."""
import unittest

from author_map_hunter_servings import MODEL, PROTOTYPES
from inventory import component_map, load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import saved_pose


class HunterServingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        cls.rows = {e['id']:e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type')=='entity'}

    def test_serving_variants_keep_pinned_sprite_and_tint(self):
        self.assertEqual(len(self.models), 28)
        from author_map_hunter_servings import PREFIXES
        bound = [p for name in ('settings', 'kitchen')
                 for m in load_yaml(MODEL.with_name(f'colony_architecture_hunter_{name}.yml').read_bytes())
                 for p in m.get('sourcePrototypes', []) if p.startswith(PREFIXES)]
        self.assertTrue(set(bound).isdisjoint(self.models))
        self.assertEqual(len(set(bound)), 24)
        self.assertEqual(len(set(bound).union(self.models)), 52)
        for owner,m in self.models.items():
            with self.subTest(owner=owner):
                row = self.rows[owner]
                sprite = {**component_map(self.rows.get(row['parent'],{})).get('Sprite',{}), **component_map(row).get('Sprite',{})}
                self.assertEqual(m['sourcePrototypes'],[owner])
                self.assertEqual(m['referenceRsi'],sprite['sprite'])
                self.assertEqual(m['referenceTint'],sprite['layers'][0].get('color','#FFFFFF'))
                self.assertEqual(vector(m['groundOffset']),
                                 tuple(round(x*32)/32 for x in vector(sprite.get('offset','0,0'))))
                self.assertEqual(saved_pose(m,dict(Sprite=sprite),{},normalize_tint),(m['referenceState'],None))
                other = dict(sprite, layers=[dict(state=m['referenceState'],color='#008080')])
                self.assertIsNone(saved_pose(m,dict(Sprite=other),{},normalize_tint)[0])

    def test_shelf_models_keep_original_owners(self):
        shelf = MODEL.with_name('colony_architecture_hunter_shelf_equipment.yml')
        mounted = {p for m in load_yaml(shelf.read_bytes()) for p in m.get('sourcePrototypes',[])}
        self.assertTrue(mounted.isdisjoint(self.models))
