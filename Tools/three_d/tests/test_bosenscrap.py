# CMU14 - saved fixture artwork and contact validation.
"""Exact Bosenmori scrap colors, stock pivot and shared crate/table support."""
import unittest

import numpy as np
from author_map_bosenscrap import ART, ID, MODEL, OWNER, Sources
from inventory import load_yaml
from placement import vector
from scene import normalize_tint
from sheet_pile_placement import fit_garden_piles
from sprite_states import resolve_scene_pose


class BosenScrapTest(unittest.TestCase):
    def setUp(self):
        self.model, = load_yaml(MODEL.read_bytes())
        self.defaults = {'Sprite':dict(sprite=ART,state='source',noRot=True,drawdepth='Items')}

    def test_projection(self):
        original = np.asarray(Sources().frame(ART,'source')).copy()
        original[original[:,:,3]==0]=0
        result=np.zeros_like(original)
        for part in self.model['parts']:
            x,y,z=vector(part['min'])
            u,v,w=vector(part['max'])
            self.assertEqual(z,0)
            region=result[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]
            self.assertTrue(np.all(region==0))
            region[:]=list(bytes.fromhex(part['color'][1:]))
        np.testing.assert_array_equal(original,result)

    def test_offset_and_layer(self):
        item=dict(prototype=OWNER,modelId=ID,matchKind='exact',yaw=0)
        for offset in ('0.15625,0.0625','-0.1875,0.03125'):
            self.assertTrue(resolve_scene_pose(item,self.model,self.defaults,{'Sprite':dict(offset=offset)},normalize_tint))
            self.assertEqual(item['initializedSpriteOffset'],[0,0])
        self.assertFalse(resolve_scene_pose(item,self.model,self.defaults,{'Sprite':dict(state='unknown')},normalize_tint))

    def test_order_and_removal(self):
        records={k:dict(prototype=OWNER,components={'Transform':dict(parent=1)})for k in (8,3,4)}
        def pile():
            items=[dict(id=k,modelId=ID,prototype=OWNER,matchKind='exact',position=[.5,.5,0],yaw=0,
                        renderOffset=[0,0,.632]) for k in reversed(records)]
            fit_garden_piles(items,{ID:self.model},{},records,{OWNER:self.defaults},{ID})
            return {i['id']:i['renderOffset'][2] for i in items}
        self.assertEqual(pile(),{8:.632,3:.666,4:.700})
        for uid,observed in ((8,33),(3,22),(4,11)):
            records[uid]['observedClientUid']=observed
        self.assertEqual(pile(),{4:.632,3:.666,8:.700})
        del records[3]
        self.assertEqual(pile(),{4:.632,8:.666})
        records[8]['components']['Transform']['parent']=2
        self.assertEqual(pile(),{4:.632,8:.632})
