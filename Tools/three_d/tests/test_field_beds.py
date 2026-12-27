"""Exact field-bed defaults and fallback on unsupported visual layers."""
import unittest

from author_map_field_beds import MODEL
from field_bed_states import OWNERS, ROLL, matches
from inventory import load_yaml
from scene import resolve_fold_pose


class FieldBedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rack = MODEL.with_name('colony_architecture_hunter_bedrolls.yml')
        cls.models = {m['id']:m for path in (MODEL, rack) for m in load_yaml(path.read_bytes())
                      if m['type'] == 'cmu3DModel'}
        cls.base = {o:m for m in cls.models.values() for o in m['sourcePrototypes']}

    def test_fold_pairs(self):
        self.assertEqual(set(self.base),set(OWNERS))
        self.assertEqual(len(self.models),20)
        self.assertEqual(sum(len(m['sourcePrototypes']) for m in self.models.values()),10)
        for owner in OWNERS:
            if owner.startswith(ROLL):
                self.assertEqual(self.base[owner]['id'], 'CMU3DHunterShelf' + owner)
        for owner, m in self.base.items():
            e = dict(modelId=m['id'],prototype=owner,matchKind='exact')
            for folded in (False,True,False):
                self.assertTrue(resolve_fold_pose(e,dict(folded=folded),self.models))
                self.assertEqual(e['referenceState'],OWNERS[owner][folded])
                self.assertEqual(self.models[e['modelId']]['referencePrototype'],owner)

    def test_pinned_roll_rejects_overrides_and_occupied_state(self):
        owner = ROLL+'SouthOffset1x8'
        m = self.base[owner]
        e = dict(prototype=owner,matchKind='exact',folded=True)
        sprite = dict(sprite=m['referenceRsi'],noRot=True,enableOverrideDir=True,overrideDir='South',
                      offset='0.03125,0.25',layers=[dict(state='bedroll')])
        defaults = dict(Sprite=sprite,Foldable=dict(folded=True))
        self.assertTrue(matches(e,m,defaults,dict(components={})))
        for override in (dict(Strap=dict(buckledEntities=[32])),dict(Sprite=dict(offset='0,0')),
                         dict(Appearance={}),dict(Foldable=dict(folded='unknown'))):
            self.assertFalse(matches(e,m,defaults,dict(components=override)))
        sprite['overrideDir'] = 'West'
        self.assertFalse(matches(e,m,defaults,dict(components={})))
