"""Dropped medical storage only. In-hand sprites remain with the client."""
import unittest

from author_map_medic_belts import MODEL, OWNERS
from inventory import load_yaml
from medic_belt_states import resolve
from scene import normalize_tint


class MedicBeltTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def check_pose(self, variant, camouflage, filled, override=None):
        base = self.library['CMU3DMapMedicCarry'+variant]
        owner = base['sourcePrototypes'][int(filled)]
        entity = dict(prototype=owner, matchKind='exact', yaw=.33)
        defaults = dict(Sprite=dict(sprite=base['referenceRsi'], state='icon', drawdepth='Items', noRot=False,
                                    layers=[dict(state='icon'), dict(state='half',map=['openLayer']),
                                            dict(state='full',map=['closedLayer'])]),
                        CMStorageVisualizer=dict(storageOpen='openLayer',storageClosed='closedLayer'))
        if variant=='Bag':
            defaults['ItemCamouflage'] = dict(camouflageVariations={
                'Desert':OWNERS['BagDesert'][0], 'Urban':OWNERS['BagSnow'][0], 'Jungle':OWNERS['Bag'][0]})
        if filled:
            defaults['StorageFill'] = dict(contents=[dict(id='CMBurnKit10',amount=2)])
        record = dict(components=override or {})
        result = resolve(entity,base,defaults,record,camouflage,normalize_tint,self.library)
        if override or camouflage is None:
            self.assertFalse(result)
            self.assertIsNone(entity['modelId'])
            return
        self.assertTrue(result,entity)
        self.assertEqual(entity['spriteState'],'full' if filled else 'icon')
        suffix = {'Urban':'Snow','Desert':'Desert'}.get(camouflage,'') if variant=='Bag' else ''
        self.assertEqual(entity['modelId'],base['id']+suffix)

    def test_map_camouflage_and_fill(self):
        for variant in ('Belt','Bag'):
            for camouflage in ('Jungle','Urban','Desert'):
                for filled in (False,True):
                    self.check_pose(variant,camouflage,filled)

    def test_unknown_saved_storage_or_art(self):
        for key in ('StorageFill','Storage','Sprite','Appearance','ItemCamouflage','ContainerContainer'):
            self.check_pose('Bag','Urban',True,{key:{}})
        self.check_pose('Bag',None,False)
