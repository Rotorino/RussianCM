"""Hunter Ship trophy states, display offsets and shared pivots."""
import unittest

from author_map_trophies import MODEL, PROTOTYPES
from inventory import component_map, load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import saved_pose


class HunterTrophyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        cls.rows = {e['id']:e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type')=='entity'}

    def test_trophy_variants_keep_pinned_sprite_and_tint(self):
        self.assertEqual(len(self.models),37)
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

    def test_floor_pelts_respect_table_grid(self):
        from sheet_pile_placement import apply

        table_id = 'CMU3DHunterTablePrison1tilethickEast'
        for owner, model in self.models.items():
            if not model['referenceState'].endswith('_pelt'):
                self.assertEqual(model['placement'], 'surface')
                continue
            self.assertEqual(model['placement'], 'floor')
            dx, dy = vector(model['groundOffset'])
            for parent in (5, 6):
                pelt = dict(id=1, matchKind='exact', prototype=owner, position=[1.5, 2.5, 0],
                            modelId=model['id'], renderOffset=[dx, dy, 0], yaw=0)
                table = dict(id=2, modelId=table_id, position=[1.5, 2.5, 0], matchKind='exact', yaw=0)
                records = {1: dict(components=dict(Transform=dict(parent=5))),
                           2: dict(components=dict(Transform=dict(parent=parent)))}
                apply([pelt, table], {model['id']: model, table_id: {}}, {}, records, {})
                x, y = {'drone_pelt': (0,14), 'larva_pelt': (0,0), 'runner_pelt': (-2,0)}[model['referenceState']]
                target = [dx + x / 32, dy + y / 32, 0] if parent == 5 else [dx, dy, 0]
                self.assertEqual(pelt['renderOffset'], target)
                self.assertEqual(pelt['position'], [1.5, 2.5, 0])
