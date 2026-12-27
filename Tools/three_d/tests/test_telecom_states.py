import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from telecom_states import MODELS, POWER_LAYER, snapshot


class TelecomStatesTests(unittest.TestCase):
    def test_power_visibility_and_unknown_layers(self):
        for uid,(rsi,off,on) in MODELS.items():
            if on is None:
                continue
            with self.subTest(model=uid):
                model = {'id':uid,'referenceRsi':rsi}
                defaults = {'GenericVisualizer':{'visuals':{'enum.PowerDeviceVisuals.Powered':{
                    POWER_LAYER:{True:{'visible':True},False:{'visible':False}}}}}}
                layers = [{'state':off},{'state':on,'map':[POWER_LAYER]}]
                self.assertEqual(snapshot(model,defaults,{},layers),{'state':on})
                layers[1]['visible'] = False
                self.assertEqual(snapshot(model,defaults,{},layers),{'state':off})
                self.assertIsNone(snapshot(model,defaults,{'ApcPowerReceiver':{}},layers))
                self.assertIsNone(snapshot(model,defaults,{},layers+[{'state':'damage'}]))
