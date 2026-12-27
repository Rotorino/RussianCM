# CMU14 - saved fixture artwork and contact validation.
"""Dropped power cell source layers and tabletop fits."""
import unittest
from PIL import Image
from author_map_powerpacks import ART, MODEL, Sources, WHITE
from headwear_placement import apply
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class PowerPackTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = load_yaml(MODEL.read_bytes())

    def test_source_indicator(self):
        source = Sources()
        for model in self.entries:
            state = model['referenceState']
            light = source.frame(ART,'o2')
            self.assertEqual(light.getbbox(),(17,17,19,18))
            expected = Image.alpha_composite(source.frame(ART,state),light)
            self.assertEqual(sum(p.get('unshaded',False) for p in model['parts']),2)
            for p in model['parts']:
                if p.get('unshaded'):
                    self.assertEqual(p['surface'], WHITE)
                    self.assertEqual(p['color'], '#00CC66FF')
            for owner in model['sourcePrototypes']:
                defaults = {'Sprite':{'sprite':ART, 'layers':[
                    {'map':['enum.PowerCellVisualLayers.Base'],'state':state},
                    {'map':['enum.PowerCellVisualLayers.Unshaded'],'state':'o2','shader':'unshaded'}]},
                    'PowerCell':{},'Battery':{},'Appearance':{}}
                for saved,ok in [({},True),({'Battery':{'startingCharge':0}},True),
                                 ({'Sprite':{'offset':'0.15625,0'}},owner=='RMCPowerCellHyperEmpty'),
                                 ({'Sprite':{'color':'#ffffff'}},False),({'Appearance':{'data':{}}},False)]:
                    item=dict(matchKind='exact',prototype=owner,yaw=0)
                    self.assertEqual(resolve_scene_pose(item,model,defaults,saved,normalize_tint),ok,(saved,item))
                    if ok:
                        self.assertEqual(item['spriteState'], state)
                self.assertEqual(expected.getpixel((17,17)),(0,204,102,255))
                defaults['Sprite']['layers'][1]['state']='o1'
                self.assertFalse(resolve_scene_pose(dict(matchKind='exact',prototype=owner,yaw=0),
                                                   model,defaults,{},normalize_tint))

    def test_separate_cells(self):
        high = 'CMU3DReduxRMCPowerCellHigh'
        hyper = 'CMU3DMapHeadwearRMCPowerCellHyperEmpty'
        table = 'CMU3DSteelTable'
        for ids in ((high,hyper),(high,),(hyper,)):
            entries=[dict(id=u,modelId=m,matchKind='exact',position=[41.5,20.5,0],yaw=0)
                     for u,m in enumerate((*ids,table))]
            records={e['id']:dict(prototype=e['modelId'],components=dict(Transform=dict(parent=1))) for e in entries}
            apply(entries,{}, {},records,{})
            for entry in entries[:-1]:
                seat = [-10/32,10/32,.862] if entry['modelId']==high else [-1/32,-5.5/32,.862]
                self.assertEqual(entry['renderOffset'],seat)
                self.assertEqual(entry['support']['entity'],len(ids))
