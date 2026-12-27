# CMU14 - unpowered registers and hand weights.
"""The unpowered till uses the stock storage UI for drawer state."""
import unittest

from PIL import Image

from author_map_tills import ART, BASE, IDS, MODEL, OWNER, Sources
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class CashRegisterTest(unittest.TestCase):
    def setUp(self):
        self.models = load_yaml(MODEL.read_bytes())
        layers = [dict(state=BASE), dict(state=BASE+'-open', map=['openLayer'])]
        rule = {'Open': {'visible': True}, 'Closed': {'visible': False}}
        visuals = {'enum.SharedBagOpenVisuals.BagState': {'openLayer': rule}}
        self.defaults = dict(Sprite=dict(sprite=ART, state=BASE, layers=layers), Storage={}, Appearance={},
                             GenericVisualizer=dict(visuals=visuals))

    def test_closed_storage_even_with_cash(self):
        for saved in ({'Transform': {}}, {'ContainerContainer': {'containers': {'storagebase': {'ents': [4]}}}}):
            instance = dict(prototype=OWNER, matchKind='exact', yaw=0)
            self.assertTrue(resolve_scene_pose(instance, self.models[0], self.defaults, saved, normalize_tint))
            self.assertEqual(instance['spriteState'], BASE)

    def test_overrides_require_the_live_owner(self):
        for key in ['Sprite', 'GenericVisualizer', 'Appearance', 'UserInterface']:
            instance = dict(prototype=OWNER, matchKind='exact', yaw=0)
            self.assertFalse(resolve_scene_pose(instance, self.models[0], self.defaults, {key: {}}, normalize_tint))

    def test_inherited_register_is_not_the_same_drawer(self):
        instance = dict(prototype='RMCCashRegisterOn', matchKind='inherited', yaw=0)
        self.assertFalse(resolve_scene_pose(instance, self.models[0], self.defaults, {}, normalize_tint))

    def test_open_layer_covers_the_body(self):
        src = Sources()
        self.assertEqual([m['id'] for m in self.models], IDS)
        for i, m in enumerate(self.models):
            closed = src.frame(ART, BASE, i)
            opened = src.frame(ART, BASE+'-open', i)
            self.assertEqual(Image.alpha_composite(closed, opened).getchannel('A').tobytes(),
                             opened.getchannel('A').tobytes())
            self.assertEqual(m['referenceDirection'], i)
            self.assertEqual(m['directionalModels'], IDS)
            self.assertEqual(set(m['spriteStates']), {BASE, BASE+'-open'})
            for pose in m['spriteStates'].values():
                parts = pose['frames'][0]['parts']
                self.assertLessEqual(len(parts), 128)
                self.assertEqual(min(float(p['min'].split(',')[2]) for p in parts), 0)
