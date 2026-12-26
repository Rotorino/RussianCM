import json
import unittest

from author_map_displays import BINDINGS, MODEL, RSI, bm
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class DisplayTest(unittest.TestCase):
    def test_stock_timing_and_layers(self):
        metadata = json.loads((bm.ROOT/'Resources/Textures'/RSI/'meta.json').read_bytes())
        records = load_yaml(MODEL.read_bytes())
        self.assertEqual({r['referencePrototype'] for r in records}, set(BINDINGS) - {'RMCTelescreen'})
        self.assertEqual(len(records), 4)
        for model in records:
            owner = model['referencePrototype']
            state = BINDINGS[owner]
            raw = next(v for v in metadata['states'] if v['name']==state)
            clip = model['spriteStates'][state]
            self.assertEqual(clip['delays'], raw.get('delays', [[1]])[0])
            self.assertEqual(len(clip['frames']), len(clip['delays']))
            defaults = dict(Sprite=dict(sprite=RSI, state=state, drawdepth='WallMountedItems'))
            instance = dict(prototype=owner, matchKind='exact', yaw=0)
            self.assertTrue(resolve_scene_pose(instance,model,defaults,{},normalize_tint))
            self.assertEqual(instance['spriteState'],state)

    def test_unknown_screen_falls_back(self):
        model = load_yaml(MODEL.read_bytes())[0]
        item = dict(prototype=model['referencePrototype'], matchKind='exact', yaw=0)
        defaults = dict(Sprite=dict(sprite=RSI, state='other'))
        self.assertFalse(resolve_scene_pose(item,model,defaults,{},normalize_tint))
