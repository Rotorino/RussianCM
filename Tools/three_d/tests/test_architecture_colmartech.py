import unittest

import build_models as bm

from hunter_rack_placement import fit_rack_feet
from sprite_states import saved_pose
from scene import normalize_tint


class CabinetTests(unittest.TestCase):
    def test_bearings_require_the_actual_support(self):
        base='CMU3DShipColMarTech'
        for family,deck,offset,attached,expected in (
                ('Medical','CMMedilinkSupplyPort',(0,0),True,'RaisedDeck'),
                ('Medical','CMMedilinkSupplyPort',(.15,-.25),False,'Inset'),
                ('Wardrobe','RMCCarpetBeige1',(0,0),True,'RaisedDeck')):
            model=base+family
            for change in ('saved','removed','other grid','unanchored','wrong support','moved','missing model','hidden'):
                with self.subTest(family=family,offset=offset,change=change):
                    records={1:{'components':{'Transform':{'parent':1,'anchored':attached}}},
                             2:{'components':{'Transform':{'parent':2 if change=='other grid' else 1,
                                                           'anchored':change!='unanchored'}}}}
                    unit=dict(id=1,matchKind='exact',modelId=model,prototype='vendor',
                              position=[-78.5-offset[0],19.5-offset[1],0])
                    support=dict(id=2,matchKind='missing' if change=='hidden' else 'exact',modelId='deck',
                                 prototype='other' if change=='wrong support' else deck,
                                 position=[-78.5,19.6 if change=='moved' else 19.5,0])
                    fit_rack_feet([unit] if change=='removed' else [unit,support],records,
                                  {} if change=='missing model' else {model+expected:{}})
                    self.assertEqual(unit['modelId'],model+(expected if change=='saved' else ''))

    def test_medical_overlay_does_not_take_the_flick_mapping(self):
        model=next(m for _,group in bm.model_files(bm.WORLD_SOURCE/'colony_architecture_colmartech_service.yml')
                   for m in group if m['id']=='CMU3DShipColMarTechMedical')
        base=dict(state='off',map=['enum.VendingMachineVisualLayers.Base'])
        overlay=dict(state='normal',map=['enum.VendingMachineVisualLayers.BaseUnshaded'])
        for visible in (True,False):
            sprite=dict(sprite=model['referenceRsi'],layers=[base,dict(overlay,visible=visible)])
            state,reason=saved_pose(model,{'Sprite':sprite},{},normalize_tint)
            self.assertEqual(state,'normal' if visible else 'off',reason)
        overlay['map'].append('rmc_flick_animation')
        sprite=dict(sprite=model['referenceRsi'],layers=[base,overlay])
        self.assertIsNone(saved_pose(model,{'Sprite':sprite},{},normalize_tint)[0])
