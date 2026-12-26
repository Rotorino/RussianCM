# CMU14
"""Saved bookcases, independently composited live fill layers and row seating."""
import unittest

import numpy as np

from author_map_bookrows import ART, ID, MODEL, OWNERS
from author_redux_coverage import Sources
from build_models import part_bounds
from inventory import load_yaml
from wooden_cabinet_states import fit_bookcase_row, resolve_scene_pose


class BookcaseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, = load_yaml(MODEL.read_bytes())

    def test_pre_fill_and_fallback(self):
        stock = dict(Sprite=dict(type='Sprite', sprite=ART, snapCardinals=True,
                                 layers=[dict(state='base'), dict(state='book-0'),
                                         dict(map=['enum.StorageFillLayers.Fill'])]),
                     StorageFillVisualizer=dict(type='StorageFillVisualizer', maxFillLevels=21, fillBaseName='book'))
        for owner in OWNERS:
            for saved in [{'Transform':{}}, {'Appearance':{}}, {'Storage':{}}, {'ContainerContainer':{}},
                          {'Sprite':{'offset':'0,1'}}]:
                item = dict(prototype=owner, matchKind='exact')
                valid = 'Transform' in saved
                self.assertEqual(resolve_scene_pose(item,self.model,stock,saved,None), valid)
                self.assertEqual(item.get('spriteState'), 'book-0' if valid else None)

    def test_all_layers(self):
        src = Sources()
        rows,cols = np.indices((32,32))
        x,z = (cols-15.5)/32,(31.5-rows)/18
        self.assertEqual(set(self.model['spriteStates']), {f'book-{i}' for i in range(21)})
        for name,pose in self.model['spriteStates'].items():
            with self.subTest(name=name):
                target = src.frame(ART,'base').copy()
                target.alpha_composite(src.frame(ART,'book-0'))
                target.alpha_composite(src.frame(ART,name))
                out = np.zeros((32,32,4),np.uint8)
                parts = list(self.model['parts'])
                if name != 'book-0':
                    parts.extend(pose['frames'][0]['parts'])
                for p in sorted(parts,key=lambda p:part_bounds(p)[0][1],reverse=True):
                    a,b = part_bounds(p)
                    color = bytes.fromhex(p['color'][1:])
                    out[(a[0]<x)&(x<b[0])&(a[2]<z)&(z<b[2])] = list(color[:3])+[255]
                np.testing.assert_array_equal(out, np.array(target))

    def test_pair_clearance(self):
        for blocked, grid, dx in [(False,1,.042),(True,1,0),(False,2,0)]:
            records = {i:dict(components=dict(Transform=dict(parent=grid if i==0 else 1))) for i in range(4)}
            row = [dict(id=i,modelId=m,position=[i,0,0],matchKind='exact')
                   for i,m in enumerate(['CMU3DHybrisaWall',ID,ID]+(['Wall'] if blocked else []))]
            fit_bookcase_row(row[1],row,records)
            for item in row[1:3]:
                self.assertEqual(item.get('renderOffset',[0,0,0]), [dx,0,0])
