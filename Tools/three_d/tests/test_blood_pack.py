"""Check empty medical pouches and defer unverified liquid or label states."""
import unittest

from author_map_blood_pack import MODEL
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class EmptyPackTest(unittest.TestCase):
    def test_unlabelled_pack(self):
        model, = load_yaml(MODEL.read_bytes())
        sprite = dict(sprite=model['referenceRsi'], layers=[
            dict(state='bloodpack1', map=['enum.BloodPackVisuals.Fill'], visible=False),
            dict(state='bloodpack'), dict(state='blank', map=['enum.BloodPackVisuals.Label'])])
        defaults = dict(Sprite=sprite, BloodPack=dict(type='BloodPack'), Appearance={},
                        SolutionContainerManager=dict(solutions=dict(pack=dict(maxVol=300))))
        entity = dict(prototype='CMBloodPack', matchKind='exact', yaw=.3)
        self.assertTrue(resolve_scene_pose(entity.copy(), model, defaults, {}, normalize_tint))
        for component in ('SolutionContainerManager', 'BloodPack', 'CMUBloodPackType', 'Solution', 'Sprite'):
            self.assertFalse(resolve_scene_pose(entity.copy(), model, defaults, {component:{}}, normalize_tint))
        defaults['SolutionContainerManager']['solutions']['pack']['reagents'] = [{}]
        self.assertFalse(resolve_scene_pose(entity.copy(), model, defaults, {}, normalize_tint))
