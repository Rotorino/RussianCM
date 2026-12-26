"""Storage level and portable empty-state evidence for loose refuse sacks."""
import unittest

import build_models as bm
from author_map_trashbag import MODEL
from inventory import component_map, load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class RefuseSackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, = load_yaml(MODEL.read_bytes())
        path = bm.ROOT / 'Resources/Prototypes/Entities/Objects/Specific/Janitorial/trashbag.yml'
        cls.defaults = next(component_map(p) for p in load_yaml(path.read_bytes()) if p.get('id')=='TrashBag')
        cls.defaults['ContainerContainer'] = dict(containers=dict(storagebase=dict(ents=[])))

    def test_proven_empty_storage(self):
        for sprite in [{},dict(offset='-0.4375,-0.125'),dict(offset='0.25,0.6875'),dict(offset='-0.125,0.46875')]:
            entity = dict(matchKind='exact',prototype='TrashBag',yaw=0)
            self.assertTrue(resolve_scene_pose(entity,self.model,self.defaults,dict(Sprite=sprite),normalize_tint))
            self.assertEqual(entity['spriteState'],'icon-0')
            self.assertNotIn('materialOffset',entity)
        for saved in [dict(Storage={}),dict(Appearance={}),dict(StorageFillVisualizer={}),
                      dict(ContainerContainer={}),dict(Sprite=dict(state='icon-2'))]:
            entity = dict(matchKind='exact',prototype='TrashBag',yaw=0)
            self.assertFalse(resolve_scene_pose(entity,self.model,self.defaults,saved,normalize_tint))

    def test_four_increasing_fill_levels(self):
        states = self.model['spriteStates']
        self.assertEqual(set(states), {f'icon-{i}' for i in range(4)})
        heights = [max(float(p['max'].split(',')[2]) for p in states[f'icon-{i}']['frames'][0]['parts'])
                   for i in range(4)]
        self.assertTrue(all(b>a for a,b in zip(heights,heights[1:])))
