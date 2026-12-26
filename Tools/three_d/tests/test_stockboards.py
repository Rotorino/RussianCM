# CMU14 - saved fixture artwork and contact validation.
"""Source stack phases and the two edge clearances on Jeep."""
import unittest

from author_map_stockboards import ART, MODEL, PROFILES
from inventory import load_yaml
from stack_states import saved_threshold_state


class StockBoardTest(unittest.TestCase):
    def test_default_count_and_thresholds(self):
        for model in load_yaml(MODEL.read_bytes()):
            owner=model['referencePrototype']
            prefix=PROFILES[owner]
            states=[prefix,prefix+'_2',prefix+'_3']
            layer=dict(map=['base'],state='wood')
            defaults=dict(Sprite=dict(sprite=ART,layers=[layer]),Appearance={},
                          Stack=dict(baseLayer='base',stackType=owner[8:],layerStates=states))
            for count,index in ((1,0),(9,0),(10,1),(19,1),(20,2),(30,2),(None,2)):
                saved={} if count is None else dict(Stack=dict(count=count))
                self.assertEqual(saved_threshold_state(defaults,saved,layer,model['spriteStates']),(states[index],None))
            for stack in (dict(count=0),dict(count=-1),dict(maxCountOverride=10),dict(baseLayer='other')):
                self.assertIsNone(saved_threshold_state(defaults,dict(Stack=stack),layer,model['spriteStates'])[0])

    def test_no_atlas_allocation(self):
        for model in load_yaml(MODEL.read_bytes()):
            for state in model['spriteStates'].values():
                parts=state['frames'][0]['parts']
                self.assertLessEqual(len(parts),128)
                self.assertFalse(any('surface' in p for p in parts))

    def test_full_pile_support_requires_same_grid_and_full_load(self):
        from sheet_pile_placement import separate_supply_stacks
        plank='CMU3DMapSupplyMaterialWoodPlank'
        fabric='CMU3DMapSupplyMaterialDurathread'
        models={m['id']:m for m in load_yaml(MODEL.read_bytes())}
        models[fabric]=dict(parts=[])
        for same, state, supported in [(True,'wood_3',True),(False,'wood_3',False),(True,'wood',False)]:
            records={i:dict(components=dict(Transform=dict(parent=1 if same else i))) for i in (1,2)}
            def item(i,name,x,y,pose):
                return dict(id=i,modelId=name,spriteState=pose,position=[x,y,0],matchKind='exact',
                            yaw=0,geometryKey=name,renderOffset=[0,0,.837])
            upper=item(1,fabric,.09027,-.402778,'durathread_3')
            lower=item(2,plank,0,0,state)
            separate_supply_stacks([upper,lower],models,{plank:models[plank]['parts']},records)
            self.assertAlmostEqual(upper['renderOffset'][2],1.017 if supported else .837)
            self.assertEqual(upper['renderOffset'][:2],[0,0])
