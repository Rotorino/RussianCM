# CMU14 - map fixture review.
"""Dropped workshop source states and stock indicator ownership."""
import unittest

from author_map_worktools import MODEL, SOURCES
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class WorkToolsTest(unittest.TestCase):
    def test_default_and_live_poses(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertCountEqual([m['referencePrototype'] for m in models],SOURCES)
        for model in models:
            owner = model['referencePrototype']
            sprite = dict(sprite=SOURCES[owner],state='icon',noRot=False)
            defaults = dict(Sprite=sprite)
            if 'Welder' in owner:
                sprite.pop('state')
                sprite['layers'] = [dict(state='icon',map=['enum.ToggleableVisuals.Enabled']),
                                    dict(state='welder_on',shader='unshaded',visible=False,
                                         map=['enum.ToggleableVisuals.Layer'])]
                defaults.update(ItemToggle={},ToggleableVisuals=dict(spriteLayer='on'))
                self.assertIsNone(saved_pose(model,defaults,dict(ItemToggle=dict(activated=True)),normalize_tint)[0])
                pose = model['spriteStates']['welder_on']
                self.assertEqual(len(pose['frames']),2 if owner == 'RMCWelderPVE' else 4)
                for frame in pose['frames']:
                    self.assertTrue(all(p.get('unshaded') and p.get('surface') for p in frame['parts']))
            self.assertEqual(saved_pose(model,defaults,{},normalize_tint),('icon',None))
            self.assertFalse(any(p.get('unshaded') for p in model['parts']))
