"""Carry bags use the actual storage and camouflage layers."""
import unittest

from author_map_carrybags import MODEL, OWNERS, PREFIX
from inventory import load_yaml
from medic_belt_states import resolve
from scene import normalize_tint
from sheet_pile_placement import apply


class CarryBagTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def test_empty_and_closed_storage(self):
        for name,(path,states) in OWNERS.items():
            self.assertEqual(set(self.library[PREFIX+name]['spriteStates']),set(states))
            if len(states)==1:
                continue
            owner = name.removesuffix('Snow')
            base = self.library[PREFIX+owner]
            sprite = dict(sprite=base['referenceRsi'],state='icon',noRot=False,
                          layers=[dict(state='icon'),dict(state='open',map=['openLayer']),
                                  dict(state='closed',map=['closedLayer'])])
            defaults = dict(Sprite=sprite,CMStorageVisualizer=dict(storageOpen='openLayer',storageClosed='closedLayer'))
            if name!=owner:
                defaults['ItemCamouflage'] = dict(camouflageVariations=dict(Urban=path))
            for state in ('icon','closed'):
                if state=='closed':
                    defaults['StorageFill'] = dict(contents=[dict(id='CMBurnKit10')])
                item = dict(prototype=owner,matchKind='exact',yaw=.33)
                components = {}
                if owner=='RMCSatchelNorm':
                    components['Sprite'] = dict(type='Sprite',offset='0.15625,0.59375')
                self.assertTrue(resolve(item,base,defaults,dict(components=components),'Urban',normalize_tint,self.library))
                self.assertEqual(item['modelId'],PREFIX+name)
                self.assertEqual(item['spriteState'],state)
            self.assertFalse(resolve(item,base,defaults,dict(components=dict(Storage={})),
                                     'Urban',normalize_tint,self.library))

    def test_four_coincident_bags_keep_separate_heights(self):
        owner = 'CMBackpackMarine'
        model = self.library[PREFIX+owner]
        records = {u:dict(prototype=owner,components=dict(Transform=dict(parent=1))) for u in range(1042,1046)}
        items = [dict(id=u,prototype=owner,modelId=model['id'],matchKind='exact',
                      position=[-7.5,1.5,0],yaw=0) for u in reversed(records)]
        apply(items,self.library,{},records,{owner:dict(Sprite=dict(drawdepth='Items'))})
        heights = sorted(e.get('renderOffset',[0,0,0])[2] for e in items)
        for i,height in enumerate(heights):
            self.assertAlmostEqual(height,i*.292,places=5)
