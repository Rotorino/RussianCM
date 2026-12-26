# CMU14 - saved fixture artwork and contact validation.
"""Ceramic disposal geometries and original two-layer stock visuals."""
import unittest

import numpy as np
from PIL import Image

from author_map_ceramics import ART, IDS, MODEL, OWNERS, POSES, Sources, bm
from inventory import load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import resolve_scene_pose, viewer_references


class CeramicsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = load_yaml(MODEL.read_bytes())

    def test_connected_parts_and_painted_views(self):
        source = Sources()
        self.assertEqual(IDS, [m['id'] for m in self.models])
        self.assertCountEqual(OWNERS, [owner for m in self.models for owner in m['sourcePrototypes']])
        for direction, model in enumerate(self.models):
            images, refs = viewer_references(model, bm.resource_file, lambda im: im)
            self.assertEqual(model['directionalModels'], IDS)
            for key, (base, lamp) in POSES.items():
                expected = source.frame(ART, base, direction)
                if lamp:
                    expected = Image.alpha_composite(expected, source.frame(ART, lamp, direction))
                ref = images[refs[key][0].removeprefix('../generated/')]
                self.assertEqual(expected.tobytes(), ref.tobytes())
                parts = model['spriteStates'][key]['frames'][0]['parts']
                self.assertLessEqual(len(parts), 128)
                a, b = [np.asarray([vector(p[k]) for p in parts]) for k in ('min','max')]
                extent = np.minimum(b[:,None,:], b[None,:,:]) - np.maximum(a[:,None,:], a[None,:,:])
                self.assertEqual((extent > 1e-6).all(2).sum(), len(parts))
                contact = (extent >= -1e-6).all(2) & ((extent > 1e-6).sum(2) >= 2)
                fixed = a[:,2] == 0
                while not (fixed == contact[fixed].any(0)).all():
                    fixed = contact[fixed].any(0)
                self.assertTrue(fixed.all(), (model['id'],key))
                actual = Image.new('RGBA', (32,32))
                bottom = expected.getbbox()[3]
                for index in np.argsort(-a[:,1]):
                    x,y,z = a[index]
                    u,v,w = b[index]
                    actual.paste(parts[index]['color'], (round(x*32+16),bottom-round(w*32),
                                                       round(u*32+16),bottom-round(z*32)))
                self.assertEqual(expected.getchannel('A').tobytes(), actual.getchannel('A').tobytes())
                visible = np.asarray(expected)[:,:,3] > 0
                np.testing.assert_array_equal(np.asarray(expected)[visible], np.asarray(actual)[visible])

    def test_original_layers_only(self):
        defaults = dict(Sprite=dict(sprite=ART, noRot=True, layers=[
            dict(state='disposal', map=['enum.DisposalUnitVisualLayers.Base']),
            dict(state='dispover-ready', map=['enum.DisposalUnitVisualLayers.OverlayCharging'])]),
            GenericVisualizer={}, Toilet={}, DisposalUnit={})
        for owner in OWNERS:
            for saved in ({}, {'Sprite':{'color':'#00FF00'}}, {'Transform':{'anchored':False}},
                          {'Appearance':{'data':{'foo':True}}}, {'DisposalUnit':{}}):
                item = dict(id=1, prototype=owner, matchKind='exact', yaw=0)
                self.assertEqual(resolve_scene_pose(item,self.models[0],defaults,saved,normalize_tint),
                                 not saved, (owner,saved,item))
