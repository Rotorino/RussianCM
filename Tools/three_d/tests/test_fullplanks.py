# CMU14 - map fixture review.
import unittest

from author_map_material_stacks import MODEL, PLANKS
from full_plank_placement import seat_full_planks
from inventory import load_yaml


class FullPlankTest(unittest.TestCase):
    def test_existing_pose_owner(self):
        entry, = [m for m in load_yaml(MODEL.read_bytes()) if 'RMCPlankWood50' in m['sourcePrototypes']]
        self.assertEqual(entry['id'], 'CMU3DMapPlankSingles')
        self.assertEqual(set(entry['spriteStates']), set(PLANKS))
        self.assertEqual(len(entry['spriteStates']['wood_4']['frames'][0]['parts']), 8)

    def test_port_nereid_contact_is_idempotent_and_requires_support(self):
        rack = dict(id=5957, modelId='CMU3DStorageRack', matchKind='exact', yaw=0, position=[-22.5, 23.5, 0])
        wood = dict(id=23935, modelId='CMU3DMapPlankSingles', prototype='RMCPlankWood50', spriteState='wood_4',
                    matchKind='exact', yaw=0, position=[-22.485395, 23.425236, 0], renderOffset=[0, 0, .95])
        seat_full_planks([rack, wood])
        self.assertEqual(wood['renderOffset'], [0, 0, .95])
        wood['support'] = dict(entity=5957)
        seat_full_planks([rack, wood])
        seat_full_planks([rack, wood])
        self.assertEqual(wood['renderOffset'], [0, .011264, .95])
        self.assertEqual(wood['position'], [-22.485395, 23.425236, 0])
