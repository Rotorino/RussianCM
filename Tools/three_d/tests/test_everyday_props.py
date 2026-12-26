"""Dropped state, prototype pivot and time witnesses for common props."""
import unittest

from author_map_everyday_props import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class EverydayPropsTest(unittest.TestCase):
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

    def test_saved_offset_is_not_replicated(self):
        for owner,offset in [('BeachBall','0,0.875'),('RMCBible','-0.1875,0.1875')]:
            m = self.models[owner]
            e = dict(prototype=owner,matchKind='exact',yaw=1.57)
            defaults = dict(Sprite=dict(sprite=m['referenceRsi'],state='icon'))
            saved = dict(Sprite=dict(type='Sprite',offset=offset))
            self.assertTrue(resolve_scene_pose(e,m,defaults,saved,normalize_tint))
            self.assertNotIn('materialOffset',e)
            self.assertEqual(e['initializedSpriteOffset'],[0,0])
            self.assertEqual(saved['Sprite']['offset'],offset)
            saved['Sprite']['state'] = 'unknown'
            self.assertFalse(resolve_scene_pose(e,m,defaults,saved,normalize_tint))

    def test_unresolved_storage_uses_stock_visualizer(self):
        owner = 'RMCAshtrayGlass'
        model = self.models[owner]
        e = dict(prototype=owner,matchKind='exact',yaw=0)
        defaults = dict(Sprite=dict(sprite=model['referenceRsi'],layers=[dict(state='icon-0')]))
        saved = dict(Storage=dict(storedItems=[15]))
        self.assertFalse(resolve_scene_pose(e,model,defaults,saved,normalize_tint))
        self.assertIsNone(e['modelId'])

    def test_paper_tool_clock(self):
        states = self.models['CMUUniversalPaperTool']['spriteStates']
        for state,delay in [('icon',.8),('loaded',.8),('printing',.2)]:
            self.assertEqual(states[state]['delays'],[delay]*5)
            self.assertEqual(len(states[state]['frames']),5)
