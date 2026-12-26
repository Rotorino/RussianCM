"""Hunter Ship pinned layers and source offsets, including tinted trophies."""
import unittest

from author_map_hunter_bones import MODEL, PROTOTYPES, RSI
from inventory import component_map, load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import saved_pose


class HunterBoneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        cls.rows = {e['id']:e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type')=='entity'}

    def test_trophy_variants_keep_pinned_sprite_and_tint(self):
        self.assertEqual(len(self.models),67)
        for owner,m in self.models.items():
            with self.subTest(owner=owner):
                row = self.rows[owner]
                sprite = {**component_map(self.rows[row['parent']])['Sprite'], **component_map(row).get('Sprite',{})}
                self.assertEqual(m['sourcePrototypes'],[owner])
                self.assertEqual(m['referenceRsi'],RSI)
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
