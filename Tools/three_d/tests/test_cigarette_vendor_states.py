import unittest

import build_models as bm
from cigarette_vendor_states import CASH, MAPS, resolve
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import scene_variants


class CigaretteVendorTest(unittest.TestCase):
    def test_plate_and_light_follow_their_own_layers(self):
        models=load_yaml((bm.WORLD_SOURCE/'cmu_map_cigarette_vendors.yml').read_bytes())
        for model in models:
            for prototype in model['sourcePrototypes']:
                cash=prototype in CASH
                for state in (['normal-unshaded'] if cash else ['off','bright-off','broken','normal-unshaded']):
                    for panel in ([False] if cash else [False,True]):
                        layers=[dict(state='broken' if state=='broken' else 'off'),
                                dict(state='off' if state=='bright-off' else 'normal-unshaded',shader='unshaded',
                                     visible=state in ('bright-off','normal-unshaded'))]
                        if not cash:
                            layers.append(dict(state='panel',visible=panel))
                            for layer,key in zip(layers,MAPS):
                                layer['map']=[key]
                        sprite=dict(sprite=model['referenceRsi'],layers=layers,snapCardinals=not cash)
                        entity=dict(modelId=model['id'],prototype=prototype,matchKind='exact')
                        self.assertTrue(resolve(entity,model,{'Sprite':sprite},{'components':{}},normalize_tint))
                        variants={}
                        scene_variants([entity],{model['id']:model},variants)
                        parts=variants[entity['geometryKey']]
                        self.assertEqual(any(p.get('unshaded') for p in parts),state in ('bright-off','normal-unshaded'))
                        self.assertEqual(any(p['label']=='Wiring panel' for p in parts),
                                         panel and model['id'].endswith(('Brown','Komandir')))
                        layers[1]['shader']='custom'
                        self.assertFalse(resolve(entity,model,{'Sprite':sprite},{'components':{}},normalize_tint))
