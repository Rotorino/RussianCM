"""CMU14 Hunter Ship saved bucket placements."""
import unittest
from author_hunter_mop_buckets import MODEL
from inventory import load_yaml
from placement import vector


class HunterBucketTest(unittest.TestCase):
    def test_saved_offsets(self):
        buckets = load_yaml(MODEL.read_bytes())
        offsets = {tuple(vector(item["groundOffset"])) for item in buckets}
        self.assertEqual(len(buckets), 4)
        self.assertEqual(offsets, {(.125, .5625), (.125, .1875), (-.1875, .375), (-.1875, 0)})
        for item in buckets:
            self.assertEqual(vector(item["sourceSpriteOffset"]), vector(item["groundOffset"]))
            self.assertEqual(item["sourcePrototypes"], [item["referencePrototype"]])

    def test_empty_bucket_over_source_floor(self):
        for item in load_yaml(MODEL.read_bytes()):
            self.assertEqual(item["referenceTint"], "#6b675e")
            self.assertEqual(item["parts"], item["spriteStates"]["mopbucket"]["frames"][0]["parts"])
            self.assertEqual(len(item["parts"]), 22)
            floor = min(vector(p["min"])[2] for p in item["parts"])
            self.assertAlmostEqual(floor, .014 if vector(item["groundOffset"])[0] < 0 else .002)
