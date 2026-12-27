from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fire_cabinet_states import AXE_RSI, FAMILIES, model_id, select


class FireCabinetTests(unittest.TestCase):
    def test_axe_cabinet_lock_and_open_layers(self):
        from inventory import load_yaml
        source = Path(__file__).resolve().parents[3] / 'Resources/Prototypes/Entities/Structures/Wallmounts/Storage/Cabinets'
        stock = load_yaml((source/'fireaxe_cabinet.yml').read_bytes())[0]
        sprite = next(c for c in stock['components'] if c['type']=='Sprite')
        proto = 'RMCFireAxeCabinetFilled'
        defaults = {'Sprite':sprite,'ContainerContainer':{'containers':{'ItemCabinet':''}},
                    'ContainerFill':{'containers':{'ItemCabinet':['RMCFireAxe']}}}
        library = {model_id('Axe',full,pose):{'referenceRsi':AXE_RSI,'id':model_id('Axe',full,pose)}
                   for full in (False,True) for pose in ('locked','unlocked','open')}
        bound = library[model_id('Axe',True,'locked')]
        instance = {'prototype':proto,'matchKind':'exact'}
        for full in (False,True):
            for opened in (False,True):
                for locked in (False,True):
                    saved = {'Lock':{'locked':locked},'Openable':{'opened':opened}}
                    record = {'components':saved,'postMapInit':not full}
                    expected = 'open' if opened else 'locked' if locked else 'unlocked'
                    self.assertEqual(select(instance,bound,library,defaults,record,{}),
                                     library[model_id('Axe',full,expected)])
        self.assertIsNone(select(instance,bound,library,defaults,{'components':{'Lock':{'locked':'unknown'}}},{}))

    def test_saved_slot_and_map_initialization(self):
        family = 'Marine'
        rsi,_,offset,_ = FAMILIES[family]
        proto = 'RMCExtinguisherCabinetFilled'
        library = {model_id(family,full,door):{'referenceRsi':rsi,'id':model_id(family,full,door)}
                   for full in (True,False) for door in ('open','closed')}
        bound = library[model_id(family,True,'closed')]
        defaults = {'Openable':{},'Sprite':{'sprite':rsi,'offset':offset,'layers':[
            {'state':'frame'},{'state':'extinguisher','map':['enum.ItemCabinetVisuals.Layer'],'visible':True},
            {'state':'closed','map':['enum.OpenableVisuals.Layer']}]},
            'ContainerContainer':{'containers':{'ItemCabinet':''}},
            'ContainerFill':{'containers':{'ItemCabinet':['CMFireExtinguisher']}}}
        instance = {'prototype':proto,'matchKind':'exact'}
        def pose(saved,initialized,records):
            return select(instance,bound,library,defaults,{'components':saved,'postMapInit':initialized},records)
        self.assertEqual(pose({},False,{}),bound)
        self.assertEqual(pose({},True,{}),library[model_id(family,False,'closed')])
        saved = {'Openable':{'opened':True},'ContainerContainer':{'containers':{
            'ItemCabinet':{'__type_tag__':'ContainerSlot','ent':31}}}}
        self.assertEqual(pose(saved,True,{31:{'prototype':'RMCBoxFlashlights'}}),library[model_id(family,True,'open')])
        self.assertIsNone(pose(saved,True,{}))
