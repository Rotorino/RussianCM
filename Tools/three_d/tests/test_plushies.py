# CMU14 - map fixture review.
"""Exact source art and stock reflection for loose plush toys."""
import unittest

from author_map_plushies import MODEL, SOURCES
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class PlushiesTest(unittest.TestCase):
    def test_sources_and_directions(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertCountEqual([p for m in models for p in m['sourcePrototypes']], [*SOURCES,'RMCPlushieMoth'])
        self.assertEqual(len(models),18)
        for m in models:
            owner = m['referencePrototype']
            rsi,state = SOURCES[owner]
            self.assertEqual((m['referenceRsi'],m['referenceState']),(rsi,state))
            if m['sourceDirections']==4:
                self.assertEqual(m['directionalModels'][m['referenceDirection']],m['id'])
            self.assertLessEqual(len(m['parts']),128)
            self.assertGreater(len({p['max'].split(',')[-1] for p in m['parts']}),3)
            sprite = dict(sprite=rsi,state=state,noRot=False)
            if owner=='PlushieLizardMirrored':
                sprite['scale'] = '-1, 1'
            self.assertEqual(saved_pose(m,dict(Sprite=sprite),{},normalize_tint),(state,None))

    def test_lizard_reflection_is_exact(self):
        models = load_yaml(MODEL.read_bytes())
        for m in models:
            owner = m['referencePrototype']
            if owner not in ('PlushieLizard','PlushieLizardMirrored'):
                continue
            for scale in ('1, 1','-1, 1','1, -1','2, 1'):
                sprite = dict(sprite=m['referenceRsi'],state='icon',noRot=False,scale=scale)
                accepted = 'icon' if scale==('-1, 1' if owner.endswith('Mirrored') else '1, 1') else None
                self.assertEqual(saved_pose(m,dict(Sprite=sprite),{},normalize_tint)[0],accepted)
