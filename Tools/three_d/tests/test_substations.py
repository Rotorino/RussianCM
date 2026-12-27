"""Floor and wall substation state regressions."""
import unittest

from author_map_substations import FLOOR, MODEL, RSI, WALL
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class SubstationsTest(unittest.TestCase):
    def test_screen_layers(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(models), 5)
        for model in models:
            wall = model['referencePrototype'] == WALL
            state = 'screen_wall' if wall else 'screen'
            self.assertEqual(model['spriteStates'][state]['delays'], [5, .5, .5, .5])
            layers = [dict(state='substation_wall' if wall else 'substation'), dict(state=state, shader='unshaded')]
            if not wall:
                layers.append(dict(state='full', shader='unshaded'))
            defaults = dict(Sprite=dict(sprite=RSI, layers=layers, snapCardinals=not wall))
            for owner in ([WALL] if wall else FLOOR):
                instance = dict(matchKind='exact', prototype=owner, yaw=0)
                saved = dict(Battery=dict(maxCharge=25000000)) if owner == 'SubstationBasicEmpty' else {}
                self.assertTrue(resolve_scene_pose(instance, model, defaults, saved, normalize_tint))
                self.assertEqual(instance['spriteState'], state)
                self.assertFalse(resolve_scene_pose(instance, model, defaults, dict(Sprite=dict(layers=[])), normalize_tint))
