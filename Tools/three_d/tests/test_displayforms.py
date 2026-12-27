# CMU14 - map fixture review.
import unittest

import numpy as np

import scene
from author_map_displayforms import ART, STATE, IDS, MODEL, OWNER, Sources
from inventory import load_yaml
from placement import vector


class DressFormTest(unittest.TestCase):
    def test_all_directions(self):
        source = Sources()
        for direction, entry in enumerate(load_yaml(MODEL.read_bytes())):
            self.assertEqual(entry['id'], IDS[direction])
            self.assertLessEqual(len(entry['parts']), 128)
            expected = np.asarray(source.frame(ART, STATE, direction))
            actual = np.zeros_like(expected)
            for part in entry['parts']:
                x, y, z = vector(part['min'])
                a, b, c = vector(part['max'])
                self.assertTrue(y < 0 < b)
                actual[32-round(c*32):32-round(z*32), 16+round(x*32):16+round(a*32)] = (
                    *bytes.fromhex(part['color'][1:]), 255)
            np.testing.assert_array_equal(actual, expected)

    def test_occupied_or_modified_inventory_is_not_an_empty_form(self):
        registry = {'prototypes': [dict(id=OWNER, ancestors=[], classification='visual')]}
        models = load_yaml(MODEL.read_bytes())
        for extra in ({}, {'Inventory': {}}, {'ContainerContainer': {}}, {'Sprite': {'state': 'other'}}):
            records = {1: dict(id=1, prototype='', components={'Map': {}, 'Transform': {'parent': 0}},
                               componentTypes=['Transform', 'Map']),
                       2: dict(id=2, prototype=OWNER, components={'Transform': {'parent': 1}, **extra},
                               componentTypes=['Transform', *extra])}
            result = scene.build_scene({}, records, registry, models, {OWNER: {'Sprite': dict(sprite=ART)}})
            item, = result['instances']
            self.assertEqual(item.get('modelId'), None if extra else IDS[0])
