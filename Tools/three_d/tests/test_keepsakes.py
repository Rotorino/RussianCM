"""Only fixed-state stamps and toys have simple dropped poses."""
import unittest

from author_map_keepsakes import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class KeepsakeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_dropped_layers(self):
        self.assertEqual(set(self.models),set(OWNERS))
        for owner,(rsi,states) in OWNERS.items():
            m = self.models[owner]
            self.assertEqual(m['sourcePrototypes'],[owner])
            self.assertEqual(set(m['spriteStates']),set(states))
            for state in states:
                e = dict(prototype=owner,matchKind='exact',yaw=.5)
                sprite = dict(sprite=rsi,layers=[dict(state=state)])
                self.assertTrue(resolve_scene_pose(e,m,dict(Sprite=sprite),{},normalize_tint),owner)
                self.assertEqual(e['spriteState'],state)
                sprite['layers'].append(dict(state='unknown'))
                self.assertFalse(resolve_scene_pose(e,m,dict(Sprite=sprite),{},normalize_tint),owner)

    def test_exclude_unverified_appearances(self):
        for owner in ('CMPlushieTherapy', 'CMPlushieRunnerBeret', 'CMPlushieBase'):
            self.assertNotIn(owner, self.models)

    def test_dollar_thresholds_retain_stock_pivot(self):
        from author_map_dollar_stacks import MODEL as dollar_models
        for m in load_yaml(dollar_models.read_bytes()):
            owner = m['referencePrototype']
            sprite = dict(sprite=m['referenceRsi'],state=m['referenceState'],
                          layers=[dict(state='spacecash',map=['base'])])
            levels = ['spacecash'] + ['spacecash_'+str(n) for n in (10,20,50,100,200,500,1000)]
            stack = dict(baseLayer='base',stackType='Dollar',count=int(owner.removeprefix('RMCSpaceCash')),
                         layerFunction='Threshold',layerStates=levels)
            defaults = dict(Sprite=sprite,Appearance={},Stack=stack,
                            StackLayerThreshold=dict(thresholds=[10,20,50,100,200,500,1000]))
            for count,want in [(stack['count'],m['referenceState']),(49,'spacecash_20'),(999,'spacecash_500')]:
                e = dict(prototype=owner,matchKind='exact',yaw=.5)
                saved = dict(Sprite=dict(offset='-0.1875,0.28125'),Stack=dict(count=count))
                self.assertTrue(resolve_scene_pose(e,m,defaults,saved,normalize_tint))
                self.assertEqual(e['spriteState'],want)
                self.assertEqual(e['initializedSpriteOffset'],[0,0])
                saved['Sprite']['state'] = 'unknown'
                self.assertFalse(resolve_scene_pose(e,m,defaults,saved,normalize_tint))
