# CMU14 - saved fixture artwork and contact validation.
"""Stock empty overlay, vial slot, and two-shelf placement."""
import unittest
from author_map_injectors import MODEL, OWNERS
from inventory import load_yaml
from scene import normalize_tint
from sheet_pile_placement import place_medical_rack_stock
from sprite_states import saved_pose


class MedicalApplicatorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models=load_yaml(MODEL.read_bytes())

    def test_initialized_layers(self):
        slot='enum.VialVisuals.Occupied'
        for owner,m,state in zip(OWNERS,self.models,['empty','hypospray']):
            defaults=dict(Sprite=dict(sprite=m['referenceRsi'],layers=[dict(state='empty',map=[slot]),
                  dict(state='hypospray1',visible=False,map=['enum.SolutionContainerLayers.Fill'])]),
                  GenericVisualizer=dict(visuals={slot:{slot:{'false':dict(state='empty'),'true':dict(state='hypospray')}}}),
                  SolutionContainerVisuals=dict(type='SolutionContainerVisuals',maxFillLevels=6,
                      fillBaseName='hypospray',emptySpriteName='hypospray',changeColor=True),RMCHypospray={})
            if owner=='CMHyposprayWithVial':
                defaults['ContainerFill']=dict(containers={'vial':['RMCVial']})
            self.assertEqual(saved_pose(m,defaults,{},normalize_tint),(state,None))
            for override in ('ContainerContainer','Appearance','ContainerFill','Sprite'):
                self.assertIsNone(saved_pose(m,defaults,{override:{}},normalize_tint)[0])
            defaults['SolutionContainerVisuals']['emptySpriteName']='other'
            self.assertIsNone(saved_pose(m,defaults,{},normalize_tint)[0])

    # CMU14 - exercise the keys produced by the map inventory loader.
    def test_occupancy_yaml_keys(self):
        slot = 'enum.VialVisuals.Occupied'
        for owner, model, state in zip(OWNERS, self.models, ['empty', 'hypospray']):
            defaults = dict(
                Sprite=dict(sprite=model['referenceRsi'], layers=[
                    dict(state='empty', map=[slot]),
                    dict(state='hypospray1', visible=False, map=['enum.SolutionContainerLayers.Fill'])]),
                SolutionContainerVisuals=dict(type='SolutionContainerVisuals', maxFillLevels=6,
                    fillBaseName='hypospray', emptySpriteName='hypospray', changeColor=True),
                RMCHypospray={})
            if owner == 'CMHyposprayWithVial':
                defaults['ContainerFill'] = dict(containers={'vial': ['RMCVial']})
            for keys, valid in [
                ('{False: {state: empty}, True: {state: hypospray}}', True),
                ('{False: {state: hypospray}, True: {state: empty}}', False),
                ('{False: {state: empty}}', False),
                ('{0: {state: empty}, 1: {state: hypospray}}', False),
                ('{False: {state: empty}, "true": {state: hypospray}}', False),
                ('null', False),
            ]:
                defaults['GenericVisualizer'] = dict(visuals={slot: {slot: load_yaml(keys)}})
                with self.subTest(owner=owner, keys=keys):
                    result = saved_pose(model, defaults, {}, normalize_tint)
                    if valid:
                        self.assertEqual(result, (state, None))
                    else:
                        self.assertIsNone(result[0])

    def test_rack_bays_require_same_grid(self):
        m=self.models[0]
        rack='CMU3DStorageRack'
        library={rack:dict(parts=[dict(label='open shelf',max='0.4,0.275,'+z) for z in ('.208','.578')]),m['id']:m}
        items=[dict(id=i,position=[-2.5,1.5,0],modelId=k,matchKind='exact',yaw=0,renderOffset=[0,0,i])
               for i,k in enumerate([rack,'CMU3DMapGaugeCMMiniTank']+[m['id']]*4)]
        records={i:dict(components=dict(Transform=dict(parent=1 if i!=1 else 2)))for i in range(6)}
        place_medical_rack_stock(items,library,records)
        self.assertNotIn('support',items[2])
        records[1]['components']['Transform']['parent']=1
        place_medical_rack_stock(items,library,records)
        self.assertEqual([e['renderOffset'][2] for e in items[2:]],[.58,.687,.21,.317])
        self.assertEqual([e['support']['entity'] for e in items[2:]],[0,2,0,4])
