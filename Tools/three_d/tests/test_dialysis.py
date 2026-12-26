# CMU14 - saved fixture artwork and contact validation.
"""Stock unhooked tubing and every charge layer, including initialization."""
import unittest

import numpy as np
from PIL import Image
from author_map_dialysis import Sources, ART, STATES, geometry, frame
from sprite_states import dropped_dialysis_pose
from sheet_pile_placement import place_dialysis


class DialysisTest(unittest.TestCase):
    def test_loose_icon(self):
        source = Sources()
        for i,state in enumerate(STATES):
            image = source.frame(ART,'portadialysis')
            for k in ('unhooked','battery0',state):
                image = Image.alpha_composite(image,source.frame(ART,k))
            expected = np.array(image)
            expected[expected[:,:,3]==0] = 0
            actual = np.zeros_like(expected)
            parts = list(geometry(frame(source,state)))
            self.assertLessEqual(len(parts),128)
            for p in sorted(parts,key=lambda p:p['max'][2]):
                x,y,z = p['min']
                u,v,w = p['max']
                self.assertTrue(x<u and y<v and 0<=z<w)
                actual[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)] = [
                    *bytes.fromhex(p['color'][1:]),255]
            np.testing.assert_array_equal(actual,expected)
            self.assertEqual(np.count_nonzero(actual[12:18,15,:3].any(axis=1)),i)

    def test_unproven_layers_rejected(self):
        model = dict(referencePrototype='RMCPortableDialysis',spriteStates={'battery100':{}})
        layers = [
            dict(state='portadialysis'),dict(state='unhooked',map=['enum.DialysisVisualLayers.Attachment']),
            dict(state='draining',map=['enum.DialysisVisualLayers.Effect'],visible=False),
            dict(state='filtering',map=['enum.DialysisVisualLayers.Filtering'],visible=False),
            dict(state='battery0',map=['enum.DialysisVisualLayers.Battery'])]
        defaults = dict(PortableDialysis={},PowerCellSlot=dict(cellSlotId='cell_slot'),
                        ItemSlots=dict(slots=dict(cell_slot=dict(startingItem='RMCPowerCell'))),
                        GenericVisualizer=dict(visuals={'enum.DialysisVisuals.BatteryLevel':{
                            'DialysisVisualLayers.Battery':{'Full':dict(state='battery100')}}}),
                        Sprite=dict(type='Sprite',sprite=ART,layers=layers,drawdepth='Items',noRot=False))
        self.assertEqual(dropped_dialysis_pose(model,defaults,{}),('battery100',None))
        for overrides in ({'PortableDialysis':{}},{'ItemSlots':{}},{'Sprite':{'state':'hooked'}}):
            self.assertIsNone(dropped_dialysis_pose(model,defaults,overrides)[0])
        layers[2]['visible']=True
        self.assertIsNone(dropped_dialysis_pose(model,defaults,{})[0])

    def test_defibrillator_and_stack(self):
        unit = 'CMU3DMapDialysis'
        names = ['CMU3DAlmayerTable','CMU3DPortableDefibrillator',unit,unit]
        points = [(.5,.5),(.43557,.79417),(.79495,.403545),(.74807,.341045)]
        rows = [dict(id=i,prototype='RMCPortableDialysis',matchKind='exact',modelId=m,
                     position=[x,y,0],yaw=0,renderOffset=[0,0,.862])
                for i,(m,(x,y)) in enumerate(zip(names,points))]
        records = {i:dict(prototype=m,components={'Transform':{'parent':1,'pos':points[i]}})
                   for i,m in enumerate(names)}
        place_dialysis(rows,{unit:{'parts':[{'max':[0,0,.172]}]}},records,
                       {'RMCPortableDialysis':{'Sprite':{'drawdepth':'Items'}}})
        for i,z in ((2,.862),(3,1.036)):
            x,y,h = rows[i]['renderOffset']
            self.assertAlmostEqual(x+points[i][0],.5)
            self.assertAlmostEqual(y+points[i][1],.21875)
            self.assertAlmostEqual(h,z)
