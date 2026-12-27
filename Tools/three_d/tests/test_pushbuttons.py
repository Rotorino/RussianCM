"""Saved pushbutton layers and independent surrounds."""
import unittest

import build_models as bm
from author_map_pushbuttons import MODEL, SWITCH, FRAME, OWNERS
from author_redux_coverage import Sources
from inventory import component_map, load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class SignalControlTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = bm.ROOT / 'Resources/Prototypes/Entities/Structures/Wallmounts/Switches/switch.yml'
        cls.rows = {v['id']:component_map(v) for v in load_yaml(path.read_bytes()) if v.get('type') == 'entity'}
        cls.models = load_yaml(MODEL.read_bytes())

    def test_stock_layers(self):
        self.assertEqual(len(self.models),12)
        for model in self.models:
            state = model['referenceState']
            for owner in OWNERS[state]:
                parent = 'SignalButton' if state=='base' else 'ButtonFrame'
                sprite = {**self.rows[parent]['Sprite'], **self.rows[owner].get('Sprite',{})}
                defaults = dict(Sprite=sprite)
                self.assertEqual(saved_pose(model,defaults,{},normalize_tint),(state,None))
                if state=='base':
                    self.assertTrue(any(p.get('unshaded') for p in model['parts']))
                    for layers in [sprite['layers'][:-1], [*sprite['layers'][:2],dict(state='button-unshaded')]]:
                        changed = dict(Sprite=dict(sprite,layers=layers))
                        self.assertIsNone(saved_pose(model,changed,{},normalize_tint)[0])

    def test_frame_leaves_cap_clear(self):
        source = Sources()
        for direction in range(4):
            def mask(rsi,state):
                alpha = source.frame(rsi,state,direction).getchannel('A')
                return {i for i,a in enumerate(alpha.tobytes()) if a}
            button = mask(SWITCH,'base') | mask(SWITCH,'button') | mask(SWITCH,'button-unshaded')
            for frame in ('caution','caution-security'):
                self.assertTrue(button.isdisjoint(mask(FRAME,frame)))
