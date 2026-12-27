"""Single-layer dressing poses and ignored static Sprite overrides."""
import unittest

from author_map_dressings import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class DressingTest(unittest.TestCase):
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

    def test_unknown_count_layer_is_not_static(self):
        owner = 'CMGauze10'
        m = self.models[owner]
        e = dict(prototype=owner,matchKind='exact',yaw=.5)
        defaults = dict(Sprite=dict(sprite=m['referenceRsi'],state='gauze'),
                        Stack=dict(stackType='CMGauze',count=10))
        self.assertTrue(resolve_scene_pose(e,m,defaults,dict(Stack=dict(count=1)),normalize_tint))
        defaults['Stack']['layerStates']=['gauze','other']
        self.assertFalse(resolve_scene_pose(e,m,defaults,{},normalize_tint))

    def test_graft_uses_stock_drop(self):
        owner = 'CMSynthGraft'
        m = self.models[owner]
        stock = dict(Sprite=dict(sprite=m['referenceRsi'],state='line_burn'))
        for offset in (None,'-0.25,0.15625'):
            saved = dict(Sprite=dict(sprite='CMU14/Objects/Medical/nanopaste.rsi',layers=[dict(state='icon')]))
            if offset:
                saved['Sprite']['offset'] = offset
            e = dict(prototype=owner,matchKind='exact',yaw=.5)
            self.assertTrue(resolve_scene_pose(e,m,stock,saved,normalize_tint))
            self.assertEqual(e['spriteState'],'line_burn')
            self.assertNotIn('materialOffset',e)
            saved['Sprite']['layers'][0]['state'] = 'other'
            self.assertFalse(resolve_scene_pose(e,m,stock,saved,normalize_tint))
