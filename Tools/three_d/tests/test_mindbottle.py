# CMU14 - saved fixture artwork and contact validation.
"""Independent lid and fill states, rack placement and removal."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from author_map_mindbottle import MODEL, TINT
from inventory import load_yaml
from scene import normalize_tint
from sheet_pile_placement import arrange_medical_bottles
import solution_glass_states as sg


class MedicalBottleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = load_yaml(MODEL.read_bytes())[0]

    def test_stock_fill_and_lid(self):
        # CMU14 - keep the saved bottle input with the test.
        # CMU14 prior: path = Path(__file__).parents[1]/'generated/mindbottle-placement-review.json'
        path = Path(__file__).with_name('mindbottle_source.json')
        defaults = json.loads(path.read_bytes())['source'][self.model['referencePrototype']]
        poses = sg.portable_states(self.model)
        self.assertEqual(len(poses), 13)
        with patch.object(sg,'source_solution',return_value=defaults['Solution']['solution']), \
             patch.object(sg,'source_reagent',return_value={'color':TINT}):
            for boolean_keys in [False,True]:
                if boolean_keys:
                    defaults['GenericVisualizer']['visuals']['enum.OpenableVisuals.Opened']['enum.OpenableVisuals.Layer'] = {
                        True:{'visible':False},False:{'visible':True}}
                for level,amount in enumerate((0,15,30,45,59,60)):
                    for opened in (False,True):
                        saved = dict(Openable=dict(opened=opened),Solution=dict(solution=dict(
                            reagents=[dict(ReagentId='RMCMindbreakerToxin',Quantity=amount)] if amount else [])))
                        data,error=sg.saved_pose(self.model,defaults,saved,normalize_tint)
                        self.assertIsNone(error)
                        self.assertEqual(data['fillLevel'], level)
                        self.assertEqual(data['layers'][2]['visible'],not opened)
                        state=('bottles--'+('bottle-1-'+str(level) if level else 'empty')+
                               ('--open' if opened else '--closed'))
                        self.assertEqual(sg.compose_parts(self.model,data['layers']),poses[state]['frames'][0]['parts'])
            for saved in ({'GenericVisualizer':{}},{'Openable':{'opened':'yes'}}):
                self.assertIsNone(sg.saved_pose(self.model,defaults,saved,normalize_tint)[0])

    def test_shelf_preserves_holes_and_parent(self):
        rack = dict(id=0,modelId='CMU3DStorageRack',matchKind='exact',yaw=0,position=[0,0,0])
        bottles = [dict(id=i+1,modelId=self.model['id'],matchKind='exact',yaw=0,
                        position=[(i%4-1)/8,.25-.375*(i//4),0]) for i in range(8)]
        records={i:dict(components=dict(Transform=dict(parent=9))) for i in range(9)}
        arrange_medical_bottles([rack,*bottles],records)
        original = [item.pop('renderOffset') for item in bottles]
        positions = [(e['position'][0]+dx,e['position'][1]+dy) for e,(dx,dy,_) in zip(bottles,original)]
        for i,(x,y) in enumerate(positions):
            self.assertTrue(all(abs(x-u)>11/32 or abs(y-v)>.121 for u,v in positions[:i]))
        records[1]['components']['Transform']['parent']=10
        arrange_medical_bottles([rack,bottles[0],bottles[-1]],records)
        self.assertNotIn('renderOffset',bottles[0])
        self.assertEqual(bottles[-1]['renderOffset'],original[-1])
