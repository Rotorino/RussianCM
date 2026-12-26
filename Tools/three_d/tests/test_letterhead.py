"""PaperVisualizer layer order, tinted stock and unmodeled stamp fallback."""
import unittest

from author_map_letterhead import MODEL, HEADERS, OWNERS, TINTS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose, saved_pose


class LetterheadTest(unittest.TestCase):
    def test_blank_written_and_stamped(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual({m['referencePrototype'] for m in models},set(OWNERS))
        for model in models:
            owner = model['referencePrototype']
            rsi,(base,words) = OWNERS[owner]
            tint = dict(color=TINTS[owner]) if owner in TINTS else {}
            layers = [dict(state=base,**tint),dict(state=words,visible=False,map=['enum.PaperVisualLayers.Writing'],**tint)]
            if owner in HEADERS:
                layers.append(dict(state=HEADERS[owner],visible=True))
            layers.append(dict(state='paper_stamped',visible=False,map=['enum.PaperVisualLayers.Stamp']))
            defaults = dict(Sprite=dict(sprite=rsi,layers=layers,noRot=False),Paper={},PaperVisualizer={})
            self.assertEqual(saved_pose(model,defaults,{},normalize_tint),(base,None))
            saved = dict(Paper=dict(content='Test'))
            self.assertEqual(saved_pose(model,defaults,saved,normalize_tint),(words,None))
            saved['Paper']['stampState'] = 'paper_stamp-approve'
            self.assertIsNone(saved_pose(model,defaults,saved,normalize_tint)[0])
            if owner in ('CMUWYPaper','CMUResearchGrant'):
                item = dict(prototype=owner,matchKind='exact',yaw=.5)
                self.assertTrue(resolve_scene_pose(item,model,defaults,dict(Sprite=dict(offset='0.375,0.25')),
                                                   normalize_tint))
                self.assertEqual(item['initializedSpriteOffset'],[0,0])
            layers[1]['visible'] = True
            self.assertIsNone(saved_pose(model,defaults,{},normalize_tint)[0])

    def test_bosenmori_desk_uses_initialized_pivots_and_allocation_order(self):
        from sheet_pile_placement import apply

        desk = [(45991,'CMTableReinforced','CMU3DCMReinforcedTable'),
                (48743,'CMPen','CMU3DPen'),(48742,'CMPen','CMU3DPen'),
                (48741,'CMPaperBin5','CMU3DPaperBin'),(48744,'CMPen','CMU3DPen'),
                (47546,'RMCLamp','CMU3DDeskLamp')]
        files = ['cmu_map_desk_pens','cmu_map_paper_trays','garrison_smallprop_supports','garrison_utilities']
        library = {m['id']:m for file in files for m in load_yaml((MODEL.parent/(file+'.yml')).read_bytes())
                   if m['id'] in {key for _,_,key in desk}}
        items = [dict(id=i,prototype=o,modelId=key,matchKind='exact',position=[115.5,162.5,0],yaw=0,
                      initializedSpriteOffset=[0,0],renderOffset=[0,0,.974 if o=='CMPen' else 0 if i==45991 else .862])
                 for i,o,key in desk]
        records = {i:dict(prototype=o,components=dict(Transform=dict(parent=1))) for i,o,_ in desk}
        for uid,offset in [(48743,'0.1875,-0.0625'),(48742,'0.125,0.0625'),(48744,'0.03125,0.15625')]:
            records[uid]['components']['Sprite'] = dict(type='Sprite',offset=offset)
        defaults = {o:dict(Sprite=dict(drawdepth='SmallObjects' if i==48741 else 'Items')) for i,o,_ in desk}
        items[3]['geometryKey'] = 'filled'
        variants = {'filled':library['CMU3DPaperBin']['spriteStates']['paper_bin1']['frames'][0]['parts']}
        apply(items,library,variants,records,defaults)
        for item,z in zip((items[1],items[2],items[4]),(.974,1.038,1.102)):
            self.assertAlmostEqual(item['renderOffset'][2],z)
            self.assertEqual(item['position'],[115.5,162.5,0])
        self.assertAlmostEqual(items[5]['renderOffset'][1],.2845)
