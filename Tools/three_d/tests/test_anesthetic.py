"""Only the intact medical cylinder has a static source pose."""
import unittest

from author_map_anesthetic import MODEL
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class IntactTankTest(unittest.TestCase):
    def test_damage_layers(self):
        model, = load_yaml(MODEL.read_bytes())
        sprite = dict(sprite=model['referenceRsi'], layers=[
            dict(state='icon'),
            dict(state='integrity-unshaded-0', sprite='Objects/Tanks/generic.rsi',
                 map=['enum.MaxPressureVisualLayers.BaseUnshaded'], shader='unshaded', visible=False),
            dict(state='mask', sprite='Objects/Tanks/generic.rsi',
                 map=['enum.MaxPressureVisualLayers.Base'], visible=False)])
        defaults = dict(Sprite=sprite, GasTank={}, MaxPressureVisuals={}, Appearance={})
        entity = dict(prototype='CMAnestheticTankFilled', matchKind='exact', yaw=.3)
        self.assertTrue(resolve_scene_pose(entity.copy(), model, defaults, {}, normalize_tint))
        for saved in (dict(GasTank=dict(integrity=1)), dict(Appearance=dict(data={})), dict(Sprite={})):
            self.assertFalse(resolve_scene_pose(entity.copy(), model, defaults, saved, normalize_tint))
        for index in (1, 2):
            sprite['layers'][index]['visible'] = True
            self.assertFalse(resolve_scene_pose(entity.copy(), model, defaults, {}, normalize_tint))
            sprite['layers'][index]['visible'] = False
