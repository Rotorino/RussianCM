# CMU14 - colony drink stock.
"""Source-bound can labels and stock rack layout."""
import unittest

from author_map_canstock import MODEL, PREFIX, SOURCES
from inventory import load_yaml
from scene import normalize_tint
from sheet_pile_placement import arrange_can_stock
from sprite_states import resolve_scene_pose


class CanStockTest(unittest.TestCase):
    def test_opening_preserves_each_brand(self):
        models = {p:m for m in load_yaml(MODEL.read_bytes()) for p in m['sourcePrototypes']}
        self.assertCountEqual(models,SOURCES)
        for owner,rsi in SOURCES.items():
            key = 'enum.OpenableVisuals.Layer'
            rules = {'true':{'state':'icon'},'false':{'state':'icon'}}
            defaults = dict(Sprite=dict(sprite=rsi,state='icon',layers=[dict(state='icon',map=[key])]),
                            Openable={},Appearance={},
                            GenericVisualizer=dict(visuals={'enum.OpenableVisuals.Opened':{key:rules}}))
            for opened in (False,True):
                instance = dict(prototype=owner,matchKind='exact',yaw=.1)
                saved = dict(Openable=dict(opened=opened))
                self.assertTrue(resolve_scene_pose(instance,models[owner],defaults,saved,normalize_tint))
                self.assertEqual(instance['spriteState'],'icon')
            rules['true']['state'] = 'icon_open'
            self.assertFalse(resolve_scene_pose(instance,models[owner],defaults,saved,normalize_tint))

    def test_three_tiers_respect_parent(self):
        rack = dict(id=1,modelId='CMU3DStorageRack',yaw=0,position=[.5,-.5,0])
        cans = [dict(id=i,modelId=PREFIX+'CMDrinkCanAle',yaw=0,position=[.5,-.5,0]) for i in range(2,18)]
        records = {v['id']:dict(prototype=v['modelId'],components=dict(Transform=dict(parent=5 if v['id']==17 else 3)))
                   for v in [rack,*cans]}
        arranged = arrange_can_stock([rack,*cans],records)
        self.assertEqual(arranged,set(range(2,17)))
        self.assertNotIn('renderOffset',cans[-1])
        self.assertEqual(len({tuple(v['renderOffset']) for v in cans[:-1]}),15)
        for index,v in enumerate(cans[:-1]):
            self.assertAlmostEqual(v['renderOffset'][2],.95+.502*(index//6))
            self.assertEqual(v['support']['entity'],1 if index<6 else cans[index-6]['id'])
