"""Verify printed issue art and the four initialized Bosenmori manual pivots."""
import unittest

from author_map_periodicals import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class PeriodicalsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_issues_use_their_series_cover(self):
        self.assertEqual(set(self.models),set(OWNERS))
        for owner,model in self.models.items():
            rsi,(state,) = OWNERS[owner]
            defs = dict(Sprite=dict(sprite=rsi,noRot=False,state=state))
            item = dict(prototype=owner,matchKind='exact',yaw=0)
            self.assertTrue(resolve_scene_pose(item,model,defs,{},normalize_tint))
            self.assertEqual(item['spriteState'],state)
            if 'Boots' in owner:
                self.assertEqual(state,'icon-1')
            if 'Orrery' in owner:
                self.assertEqual(state,'icon-2')

    def test_technical_manual_mapper_art(self):
        owner = 'RMCIntelTechnicalManual'
        model = self.models[owner]
        rsi = model['referenceRsi']
        defs = dict(Sprite=dict(sprite=rsi,noRot=False,state='icon'))
        saved = dict(Sprite=dict(type='Sprite',sprite=rsi,layers=[dict(state='icon')]))
        for offset in ('0.3125,0.34375','0.3125,0.25','0.59375,0.03125','-0.09375,0.21875'):
            saved['Sprite']['offset'] = offset
            item = dict(prototype=owner,matchKind='exact',yaw=.25)
            self.assertTrue(resolve_scene_pose(item,model,defs,saved,normalize_tint))
            self.assertEqual(item['initializedSpriteOffset'],[0,0])
            self.assertEqual(item['spriteState'],'icon')
        saved['Sprite']['layers'][0]['state'] = 'other'
        self.assertFalse(resolve_scene_pose(dict(prototype=owner,matchKind='exact',yaw=.25),
                                            model,defs,saved,normalize_tint))
