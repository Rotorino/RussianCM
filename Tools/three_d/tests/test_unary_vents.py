"""Cover, direction and independent connector paint for the stock floor grille."""
import unittest
from unittest.mock import Mock

from air_scrubber_states import ALWAYS, PREFIX, resolve, compose, fit_unary_vents
from author_map_unary_vents import MODEL, VENT, PIPE, PASSIVE, PUMP
from inventory import load_yaml
from scene import normalize_tint


class UnaryVentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def source(self, owner):
        passive = owner in PASSIVE
        state = 'vent_passive' if passive else 'vent_off'
        layers = [dict(state='pipeUnaryConnectors',sprite=PIPE,map=['enum.PipeVisualLayers.Pipe']),
                  dict(state=state,map=[ALWAYS] if passive else ['enabled',ALWAYS])]
        defs = dict(Sprite=dict(sprite=VENT,layers=layers),AtmosPipeLayers=dict(pipeLayer=0),
                    PipeColorVisuals={},PipeAppearance={},SubFloorHide=dict(visibleLayers=[ALWAYS]))
        defs['GasPassiveVent' if passive else 'GasVentPump'] = {}
        if not passive:
            defs['GenericVisualizer'] = {}
        return defs

    def test_cover_and_color(self):
        for owner in PASSIVE+PUMP:
            defs = self.source(owner)
            root = next(m for m in self.library.values() if owner in m['sourcePrototypes'])
            for i,mid in enumerate(root['directionalModels']):
                model = self.library[mid]
                e = dict(prototype=owner,matchKind='exact',modelId=mid)
                saved = dict(id=1,components=dict(AtmosPipeColor=dict(color='#990000FF')))
                floor = Mock()
                for exposed in (True,False,True):
                    floor.check.return_value = (exposed,'source floor',None)
                    self.assertTrue(resolve(e,model,defs,saved,floor,self.library,normalize_tint))
                    floor.check.assert_called_with(1,always_visible_layers=(ALWAYS,))
                    parts,key = compose(e,model['parts'],'grille',self.library)
                    self.assertEqual(parts[:len(model['parts'])],model['parts'])
                    self.assertEqual(len(parts)>len(model['parts']),exposed)
                    if exposed:
                        self.assertEqual(e['scrubberPipe'],PREFIX+'UnaryDir'+str(i))
                        self.assertTrue(all(p['color'].endswith('0000') for p in parts[len(model['parts']):]))
                    else:
                        self.assertEqual(key,'grille')

    def test_unknown_floor_and_modified_pipe_fall_back(self):
        owner = PASSIVE[0]
        model = next(m for m in self.library.values() if owner in m['sourcePrototypes'])
        floor = Mock()
        for exposed,changes in [(None,{}),(True,dict(AtmosPipeLayers=dict(pipeLayer=1))),
                                 (True,dict(Sprite=dict(offset='0,1'))),(True,dict(AtmosPipeColor=dict(color='#11223355')))]:
            floor.check.return_value = (exposed,'unknown',None)
            e = dict(prototype=owner,matchKind='exact',modelId=model['id'])
            self.assertFalse(resolve(e,model,self.source(owner),dict(id=1,components=changes),floor,self.library,normalize_tint))
            self.assertIsNone(e['modelId'])

    def test_draw_order_and_grid_boundary(self):
        model = next(m for m in self.library.values() if PASSIVE[0] in m['sourcePrototypes'])
        ids = ['CMU3DReduxCableApcExtension',model['id'],'CMU3DMapAtmosDeviceFanDirectional','CMU3DReduxIgniter']
        group = [dict(id=i,modelId=mid,position=[2,3,0],yaw=0) for i,mid in enumerate(ids)]
        records = {i:dict(components=dict(Transform=dict(parent=1 if i<3 else 2))) for i in range(4)}
        plate = dict(parts=[dict(min=[-.1,-.1,0],max=[.1,.1,.04])])
        library = {k:plate for k in ids}
        library[model['id']] = model
        fit_unary_vents(group,library,{},records)
        self.assertAlmostEqual(group[1]['renderOffset'][2],.042)
        self.assertAlmostEqual(group[2]['renderOffset'][2],.123)
        self.assertNotIn('renderOffset',group[3])
