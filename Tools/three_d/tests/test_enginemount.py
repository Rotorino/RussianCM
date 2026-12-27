# CMU14 - empty dropship engine socket.
"""Regress the bare engine socket pose and its four stock projections."""
import unittest
from PIL import Image

from author_map_enginemount import ART, MODEL, NAMES, OWNER, STATE, Sources
from empty_utility_mount import ATTACHED, BASE, resolve_hull
from inventory import load_yaml


class EngineMountTest(unittest.TestCase):
    def setUp(self):
        self.models = load_yaml(MODEL.read_bytes())
        self.layers = [dict(state=STATE, map=[ATTACHED], rotation=180, visible=False),
                       dict(state=STATE, map=[BASE])]
        self.defaults = dict(Sprite=dict(type='Sprite', sprite=ART, layers=self.layers),
                             DropshipEnginePoint={})

    def empty(self, saved, match='exact'):
        instance = dict(prototype=OWNER, matchKind=match)
        resolve_hull(instance, self.models[0], self.defaults, saved)
        return instance.get('hullMountPose') == 'empty'

    def test_attachment_ownership(self):
        self.assertTrue(self.empty({'Transform': {'rot': '3.141592653589793 rad'}}))
        self.assertFalse(self.empty({}, 'inherited'))
        for key in ('Sprite', 'Appearance', 'DropshipEnginePoint', 'DropshipPointVisuals'):
            self.assertFalse(self.empty({key: {}}))
        for container in ({'ent': 123}, {'ents': [123]}, {'ents': 'unknown'}):
            self.assertFalse(self.empty({'ContainerContainer': {'containers': {'slot': container}}}))
        self.layers[0]['visible'] = True
        self.assertFalse(self.empty({}))

    def test_original_pixels(self):
        src = Sources()
        self.assertEqual([m['id'] for m in self.models], NAMES)
        for i, model in enumerate(self.models):
            self.assertEqual(model['sourcePrototypes'], [OWNER] if not i else [])
            self.assertEqual(model['directionalModels'], NAMES)
            self.assertTrue(model['emptyHullMount'])
            image = Image.new('RGBA', (64, 64))
            for part in model['parts']:
                x, y, z = map(float, part['min'].split(','))
                a, b, h = map(float, part['max'].split(','))
                self.assertEqual(z, 2.75)
                self.assertTrue(z < h <= 2.76)
                image.paste(part['color'], tuple(round(32*v) for v in (1+x, 1-b, 1+a, 1-y)))
            actual = image.rotate((0, 180, 90, -90)[i])
            expected = src.frame(ART, STATE, i)
            self.assertEqual(actual.tobytes(), expected.tobytes())
