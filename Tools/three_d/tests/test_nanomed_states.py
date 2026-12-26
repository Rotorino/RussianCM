import unittest

import build_models as bm
import inventory
from layout import inside_wall_parts
from scene import normalize_tint
from sprite_states import resolve_scene_pose, scene_variants


class NanoMedStateTests(unittest.TestCase):
    def test_adjacent_wall_keeps_selected_overlay_and_mirror(self):
        model, = inventory.load_yaml((bm.WORLD_SOURCE/'cmu_map_nanomed.yml').read_bytes())
        defaults = {'Sprite':{'sprite':model['referenceRsi'],
                              'layers':[{'state':'off'},{'state':'normal-unshaded'}]}}
        for overlay in ('normal-unshaded','deny-unshaded','eject-unshaded','off','panel'):
            layers = [{'state':'off'}, {'state':overlay}] if overlay != 'off' else [
                {'state':'off'}, {'state':'normal-unshaded','visible':False}]
            entity = dict(id=1,prototype='RMCNanoMed',modelId=model['id'],matchKind='exact',
                          geometryKey=model['id']+':inside-wall')
            supported = resolve_scene_pose(entity,model,defaults,{'Sprite':{'layers':layers}},normalize_tint)
            self.assertEqual(supported,overlay != 'panel')
            if not supported:
                continue
            variants = {}
            scene_variants([entity],{model['id']:model},variants)
            expected = inside_wall_parts(model['spriteStates'][overlay]['frames'][0]['parts'])
            self.assertEqual(variants[entity['geometryKey']],expected)
            self.assertEqual(entity['spriteState'],overlay)
