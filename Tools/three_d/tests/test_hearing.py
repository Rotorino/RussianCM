"""Grounded hearing protection, radio headsets and headphone toggles."""
import unittest

import build_models as bm
from author_map_hearing import MODEL, OWNERS
from inventory import component_map, load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose, saved_pose


class HearingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        path = bm.ROOT / 'Resources/Prototypes/Entities/Clothing/Multiple/misc.yml'
        cls.phones = next(component_map(p) for p in load_yaml(path.read_bytes())
                          if p.get('id')=='ClothingMultipleHeadphones')

    def test_headphone_visualizer_and_notes(self):
        model = self.models['ClothingMultipleHeadphones']
        for enabled, expected in [(False,'icon'),(True,'icon-on')]:
            state = saved_pose(model,self.phones,dict(ItemToggle=dict(activated=enabled)),normalize_tint)
            self.assertEqual(state,(expected,None))
        frames = model['spriteStates']['icon-on']['frames']
        self.assertEqual(len(frames),8)
        for frame in frames:
            notes = [p for p in frame['parts'] if p['label']=='Music notes']
            self.assertTrue(notes)
            self.assertGreater(min(float(p['min'].split(',')[2]) for p in notes),.15)
        for changed in [dict(GenericVisualizer={}), dict(ItemToggle=dict(activated='true')),
                        dict(Appearance=dict(data={'color':'Red'}))]:
            self.assertIsNone(saved_pose(model,self.phones,changed,normalize_tint)[0])

    def test_earmuffs_use_initialized_sprite_pivot(self):
        model = self.models['RMCEarmuffs']
        defaults = dict(Sprite=dict(sprite=OWNERS['RMCEarmuffs'][0],state='icon'))
        for offset in ('0.09375,-0.09375','-0.0625,0.15625'):
            entity = dict(matchKind='exact',prototype='RMCEarmuffs',yaw=0)
            self.assertTrue(resolve_scene_pose(entity,model,defaults,dict(Sprite=dict(offset=offset)),normalize_tint))
            self.assertEqual(entity['initializedSpriteOffset'],[0,0])
            self.assertNotIn('materialOffset',entity)

    def test_radio_owners_keep_their_own_colors(self):
        for owner in ('CMHeadset','RMCHeadsetDistressWeYa'):
            rsi,(state,) = OWNERS[owner]
            sprite = dict(Sprite=dict(sprite=rsi,state=state))
            self.assertEqual(saved_pose(self.models[owner],sprite,{},normalize_tint),(state,None))
