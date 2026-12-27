"""Directional sofa and Bosenmori client sprite regressions."""
import unittest

from author_map_sofas import MODEL, RSI, STOCK
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class SofaTest(unittest.TestCase):
    def test_directions_and_mapped_substitutions(self):
        models = {m['id']: m for m in load_yaml(MODEL.read_bytes())}
        self.assertEqual(len(models), 8)
        for owner, state in STOCK.items():
            root = models['CMU3DMapSeat'+owner+'South']
            self.assertEqual(root['sourcePrototypes'], [owner])
            for i, name in enumerate(root['directionalModels']):
                self.assertEqual(models[name]['referenceDirection'], i)
                self.assertEqual(models[name]['referenceState'], state)
        source = dict(Sprite=dict(sprite=RSI, state='sofa', noRot=True))
        for exact in ('7ea37c412bf59c9538f4', 'a6cfadd6386747514486', '44d73d71006c4d91079a', 'other'):
            instance = dict(matchKind='exact', prototype='RMCSofa', yaw=0)
            saved = dict(Sprite=dict(sprite='CMU14/Bosenmori/Exact/'+exact+'.rsi', state='source'))
            matched = resolve_scene_pose(instance, models['CMU3DMapSeatRMCSofaSouth'], source, saved, normalize_tint)
            self.assertEqual(matched, exact != 'other')
            if matched:
                self.assertEqual(instance['spriteState'], 'sofa')
