"""Printed cartons preserve exact stock layer order and visibility."""
import unittest

from author_map_printboxes import MODEL, OWNERS, RSI
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose, saved_pose


class PrintBoxTest(unittest.TestCase):
    def test_layer_composition(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(models), 8)
        for model in models:
            owner = model['referencePrototype']
            with self.subTest(owner=owner):
                base, ink = OWNERS[owner]
                sprite = dict(sprite=RSI, noRot=False, layers=[dict(state=base),dict(state=ink)])
                if owner != 'BoxMouthSwab':
                    sprite['state'] = 'box'
                defaults = dict(Sprite=sprite)
                self.assertEqual(saved_pose(model, defaults, {}, normalize_tint), (base,None))
                for alternative in ([dict(state=base)], list(reversed(sprite['layers'])),
                                    [dict(state=base),dict(state=ink,visible=False)],
                                    [dict(state=base),dict(state=ink,color='#007788')]):
                    self.assertIsNone(saved_pose(model, defaults, dict(Sprite=dict(layers=alternative)), normalize_tint)[0])
                self.assertIsNone(saved_pose(model, defaults, dict(Sprite=dict(color='#FFEEAA')), normalize_tint)[0])
                if owner in ('BoxInflatable','BoxFlare'):
                    entity = dict(modelId=model['id'],prototype=owner,matchKind='exact',yaw=0)
                    self.assertTrue(resolve_scene_pose(entity,model,defaults,
                                                       dict(Sprite=dict(offset='0.09375,0.34375')),normalize_tint))
                    self.assertNotIn('materialOffset',entity)
