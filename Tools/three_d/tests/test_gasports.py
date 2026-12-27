# CMU14 - saved fixture artwork and contact validation.
"""Only covered ports with a known plate and connector layout receive this model."""
import unittest

from author_map_gasports import MODEL, ART, ID, STATE
from gas_port_states import ALWAYS, PORTS, resolve
from inventory import load_yaml
from scene import normalize_tint
from sheet_pile_placement import fit_port_canisters


class GasPortTest(unittest.TestCase):
    def setUp(self):
        self.model, = load_yaml(MODEL.read_bytes())
        self.source = dict(GasPort={},Sprite=dict(sprite=ART,visible=False,layers=[
            dict(sprite='Structures/Piping/Atmospherics/pipe.rsi',state='pipeUnaryConnectors',
                 map=['enum.PipeVisualLayers.Pipe']),dict(state=STATE,map=[ALWAYS])]))

    def test_covered_port_ignores_hidden_pipe_paint(self):
        for proto in PORTS:
            item=dict(prototype=proto,matchKind='exact',modelId=ID,yaw=0)
            record=dict(components={'Transform':{},'AtmosPipeColor':{'color':'Blue'}})
            self.assertTrue(resolve(item,self.model,self.source,record,normalize_tint,False))
            self.assertEqual(item['spriteState'],STATE)

    def test_unproven_layers_fall_back(self):
        for exposed,saved in [(None,{}),(True,{}),(False,{'Sprite':{'visible':False}})]:
            item=dict(prototype='GasPort',matchKind='exact',modelId=ID,yaw=0)
            self.assertFalse(resolve(item,self.model,self.source,dict(components=saved),normalize_tint,exposed))
            self.assertIsNone(item['modelId'])

    def test_canister_seats_on_same_grid_only(self):
        port=dict(id=1,modelId=ID,matchKind='exact',position=[0,0,0])
        tank=dict(port,id=2,modelId='CMU3DReduxCMUCanisterOxygen')
        records={u:dict(components={'Transform':{'parent':u}}) for u in (1,2)}
        fit_port_canisters([port,tank],{ID:self.model},{},records)
        self.assertNotIn('renderOffset',tank)
        records[1]=records[2]
        fit_port_canisters([port,tank],{ID:self.model},{},records)
        self.assertAlmostEqual(tank['renderOffset'][2],.056)
