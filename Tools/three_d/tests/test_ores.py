"""Hunter Ship material counts, display offsets and shared pivots."""
import unittest

from author_map_ores import MODEL, PROTOTYPES
from inventory import component_map, load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import saved_pose


class HunterOreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        cls.rows = {e['id']:e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type')=='entity'}

    def test_ore_variants_keep_pinned_sprite_and_tint(self):
        self.assertEqual(len(self.models),25)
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

    def test_inherited_stack_does_not_select_vanilla_art(self):
        model = self.models['CMUHunterShipPlacedBaseItemCoalOreSouthOffset11x8']
        owner = model['referencePrototype']
        sprite = component_map(self.rows[owner])['Sprite']
        defaults = dict(Sprite=dict(sprite, state='coal'), Stack=dict(stackType='Coal'))
        for count in (1, 25, 50):
            saved = dict(Stack=dict(count=count))
            self.assertEqual(saved_pose(model, defaults, saved, normalize_tint), ('Coal_ore',None))
        defaults['Stack']['layerStates'] = ['other']
        self.assertIsNone(saved_pose(model, defaults, {}, normalize_tint)[0])
