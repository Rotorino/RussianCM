# CMU14 - saved fixture artwork and contact validation.
"""Folded tent projections, two-layer selection and duplicate roll support."""
import unittest

import numpy as np
from author_map_bundledtents import ART, MODEL, PREFIX, Sources, projection
from inventory import load_yaml
from placement import vector
from scene import normalize_tint
from sheet_pile_placement import fit_garden_piles
from sprite_states import saved_pose


class BundledTentTest(unittest.TestCase):
    def setUp(self):
        self.models = {m['id'].removeprefix(PREFIX):m for m in load_yaml(MODEL.read_bytes())}

    def test_source(self):
        source=Sources()
        self.assertEqual(set(self.models),{'Big','Extended','Standard','StandardMedical'})
        for variant,m in self.models.items():
            image=np.asarray(projection(source,variant)).copy()
            image[image[:,:,3]==0]=0
            actual=np.zeros_like(image)
            self.assertLessEqual(len(m['parts']),128)
            for p in m['parts']:
                x,y,z=vector(p['min'])
                u,v,w=vector(p['max'])
                self.assertLess(z,w)
                region=actual[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]
                self.assertTrue(np.all(region==0))
                region[:]=list(bytes.fromhex(p['color'][1:]))
            np.testing.assert_array_equal(actual,image)

    def test_medical_mark(self):
        model=self.models['StandardMedical']
        sprite=dict(sprite=ART,layers=[dict(state='base_tent'),dict(state='med_base')],noRot=False)
        self.assertEqual(saved_pose(model,{'Sprite':sprite},{},normalize_tint),('base_tent',None))
        for mark in [dict(state='med_base',visible=False),dict(state='other'),dict(state='med_base',color='#FF0000')]:
            sprite['layers'][1]=mark
            self.assertIsNone(saved_pose(model,{'Sprite':sprite},{},normalize_tint)[0])

    def test_duplicate_roll_support(self):
        m=self.models['Big']
        owner=m['referencePrototype']
        items=[dict(id=k,modelId=m['id'],prototype=owner,matchKind='exact',position=[.5,.5,0],
                    yaw=0,renderOffset=[0,0,.772]) for k in (50017,50016)]
        records={k:dict(prototype=owner,components={'Transform':dict(parent=1)})for k in (50016,50017)}
        fit_garden_piles(items,{m['id']:m},{},records,{owner:{'Sprite':dict(drawdepth='Items')}},{m['id']})
        self.assertEqual(items[0]['renderOffset'],[0,0,1.114])
        self.assertEqual(items[0]['support']['entity'],50016)
        self.assertEqual(items[1]['renderOffset'],[0,0,.772])
