"""Stock engineering supplies and the open toolkit."""
import unittest

from author_map_engineeringstock import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose, saved_pose


class EngineeringStockTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_stack_count_has_no_mapped_layer(self):
        self.assertEqual(set(OWNERS),set(self.models))
        for name,count in [('CMUInflatableDoorFolded',10),('CMUInflatableWallFolded',25)]:
            self.assertEqual(self.models[name]['parts'],self.models[name+'1']['parts'])
            for n in (1,count):
                rsi,(state,) = OWNERS[name]
                defs = dict(Sprite=dict(sprite=rsi,noRot=False,state=state),Stack=dict(count=count,stackType=name.removesuffix("Folded")))
                self.assertEqual(saved_pose(self.models[name],defs,dict(Stack=dict(count=n)),normalize_tint),
                                 (state,None))

            for bad in [dict(count=0),dict(count=1,stackType='Other'),dict(count=1,layerStates=[state])]:
                self.assertIsNone(saved_pose(self.models[name],defs,dict(Stack=bad),normalize_tint)[0])

    def test_closed_toolkit_and_client_only_offsets(self):
        for owner in ('RMCEngineerKit','CMAPCElectronics','RMCFlightRecorderColonyProp'):
            model = self.models[owner]
            rsi,states = OWNERS[owner]
            sprite = dict(sprite=rsi,noRot=False)
            defaults = dict(Sprite=sprite)
            if owner=='RMCEngineerKit':
                sprite['layers'] = [dict(state='toolkit'),dict(state='toolkit_empty',map=['openLayer'],visible=False)]
                rules = {'Open':dict(visible=True),'Closed':dict(visible=False)}
                defaults['Storage'] = {}
                defaults['GenericVisualizer'] = dict(visuals={'enum.SharedBagOpenVisuals.BagState':dict(openLayer=rules)})
                self.assertIsNone(saved_pose(model,defaults,dict(Storage={}),normalize_tint)[0])
                self.assertIn('toolkit_empty',model['spriteStates'])
            else:
                sprite['state'] = states[0]
            item = dict(prototype=owner,matchKind='exact',yaw=.25)
            saved = dict(Sprite=dict(type='Sprite',offset='0.21875,0.03125'))
            self.assertTrue(resolve_scene_pose(item,model,defaults,saved,normalize_tint))
            self.assertEqual(item['spriteState'],states[0])
            self.assertEqual(item['initializedSpriteOffset'],[0,0])

    def test_hybrisa_kit_rack_recomputes_the_whole_stack(self):
        from sheet_pile_placement import apply

        saved = [(5983,'CMPillCanisterTricordrazine','CMU3DMapSmallCaseCMPillCanister','cmu_map_smallcases'),
                 (6805,'CMRack','CMU3DStorageRack','garrison_models'),
                 (16726,'RMCEngineerKit','CMU3DMapEngineeringStockRMCEngineerKit','cmu_map_engineeringstock'),
                 (28115,'RMCSheetCardboard1','CMU3DMapSheetCardboard','cmu_map_material_stacks'),
                 (30436,'RMCToolboxElectricalFilled','CMU3DElectricalToolbox','garrison_smallprops')]
        library = {key:next(m for m in load_yaml((MODEL.parent/(file+'.yml')).read_bytes()) if m['id']==key)
                   for _,_,key,file in saved}
        items = [dict(id=i,prototype=o,modelId=key,matchKind='exact',position=[-41.5,-165.5,0],yaw=0)
                 for i,o,key,_ in saved]
        records = {i:dict(prototype=o,components=dict(Transform=dict(parent=1))) for i,o,*_ in saved}
        defaults = {o:dict(Sprite=dict(drawdepth='Objects' if i==6805 else 'Items')) for i,o,*_ in saved}
        items[0]['renderOffset'] = [0,0,1.297]
        apply(items,library,{},records,defaults)
        for item,parent,z in zip([items[0],*items[2:]],[6805,5983,16726,28115],[.95,1.167,1.386,1.394]):
            self.assertEqual(item['support']['entity'],parent)
            self.assertAlmostEqual(item['renderOffset'][2],z)
            self.assertEqual(item['position'],[-41.5,-165.5,0])
