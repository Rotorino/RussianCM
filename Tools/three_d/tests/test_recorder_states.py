import unittest

import build_models as bm
from inventory import load_yaml
from recorder_states import resolve
from scene import normalize_tint
from sprite_states import scene_variants


class RecorderStatesTest(unittest.TestCase):
    def test_stock_tape_visualizer_preserves_the_painted_side(self):
        _,model=load_yaml((bm.WORLD_SOURCE/'cmu_map_recorders.yml').read_bytes())
        path=bm.ROOT/'Resources/Prototypes/_RMC14/Entities/Objects/Devices/universal_recorder.yml'
        prototype=next(p for p in load_yaml(path.read_bytes()) if p.get('id')=='RMCUniversalRecorderTapeBase')
        defaults={c['type']:c for c in prototype['components']}
        for face in ('cassette_regulation','cassette_flip'):
            layers=[{**defaults['Sprite']['layers'][0],'state':face},defaults['Sprite']['layers'][1]]
            for side in ('Front','Back'):
                for loose in (False,True):
                    for owner in (
                        {'UniversalRecorderTapeRuntime':{'side':side,'unspooled':loose}},
                        {'Appearance':{'data':{'enum.UniversalRecorderTapeVisuals.Side':side,
                                               'enum.UniversalRecorderTapeVisuals.Unspooled':loose}}}):
                        saved={**owner,'Sprite':{'layers':layers}} if face=='cassette_flip' else owner
                        entity=dict(matchKind='exact',prototype='RMCUniversalRecorderTape',modelId=model['id'])
                        self.assertTrue(resolve(entity,model,defaults,{'components':saved},normalize_tint))
                        self.assertEqual((entity['spriteState'],entity['unspooledRibbon']),(face,loose))

    def test_cassette_sides_and_ribbon_are_independent(self):
        _,model=load_yaml((bm.WORLD_SOURCE/'cmu_map_recorders.yml').read_bytes())
        for side in ('cassette_regulation','cassette_flip'):
            for loose in (False,True):
                layers=[dict(state=side,map=['enum.UniversalRecorderTapeVisualLayers.Base']),
                        dict(state='ribbon_overlay',map=['enum.UniversalRecorderTapeVisualLayers.Ribbon'],visible=loose)]
                defaults={'Sprite':dict(sprite=model['referenceRsi'],layers=layers)}
                entity=dict(matchKind='exact',prototype='RMCUniversalRecorderTape',modelId=model['id'])
                self.assertTrue(resolve(entity,model,defaults,{'components':{}},normalize_tint))
                variants={}
                scene_variants([entity],{model['id']:model},variants)
                parts=variants[entity['geometryKey']]
                self.assertEqual(any(p['label']=='Loose ribbon' for p in parts),loose)
                self.assertEqual(entity['spriteState'],side)
                layers[1]['offset']='0.1,0.1'
                self.assertFalse(resolve(entity,model,defaults,{'components':{}},normalize_tint))

    def test_stopped_empty_recorder_accepts_data_only_component_markers(self):
        model,_=load_yaml((bm.WORLD_SOURCE/'cmu_map_recorders.yml').read_bytes())
        layers=[dict(state='taperecorder_empty',map=['enum.UniversalRecorderVisualLayers.Base'])]
        defaults={'Sprite':dict(sprite=model['referenceRsi'],layers=layers)}
        entity=dict(matchKind='exact',prototype='RMCUniversalRecorderEmpty',modelId=model['id'])
        saved={'UniversalRecorderRuntime':{'type':'UniversalRecorderRuntime'}}
        self.assertTrue(resolve(entity,model,defaults,{'components':saved},normalize_tint))
        saved['UniversalRecorderRuntime']['state']='Playing'
        self.assertFalse(resolve(entity,model,defaults,{'components':saved},normalize_tint))
