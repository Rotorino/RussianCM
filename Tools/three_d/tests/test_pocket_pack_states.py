"""Check compositing, saved storage and coincident matchboxes."""
import unittest

from author_map_pocket_packs import MODEL
from inventory import load_yaml
from pocket_pack_states import BOX, TUBE, OWNERS, saved_state, source_layers, states
from sheet_pile_placement import apply


class PocketPackStatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_pose_coverage_and_prefix(self):
        self.assertEqual(self.models.keys(), OWNERS.keys())
        for owner, model in self.models.items():
            self.assertEqual(set(model['spriteStates']), set(states(owner)))
        self.assertEqual(source_layers('RMCTarbackCase', 'cig2'), ['closed','open','cig1','cig2'])
        self.assertEqual(source_layers(BOX, 'matchbox-4'), ['matchbox','matchbox-4'])

    def test_partial_saved_pack_is_closed(self):
        owner = 'RMCCigarettePackLuckySloths'
        counters = [f'cig{i}' for i in range(1,21)]
        controls = {'Open':{'visible':True}, 'Closed':{'visible':False}}
        layers = [dict(state='closed'), dict(state='open', map=['openLayer'], visible=False)]
        layers.extend(dict(state=s, map=[s], visible=False) for s in counters)
        default = dict(Storage={}, Sprite=dict(sprite=OWNERS[owner], layers=layers),
                       ItemCounter=dict(composite=True, layerStates=counters),
                       GenericVisualizer=dict(visuals={'enum.SharedBagOpenVisuals.BagState':{'openLayer':controls}}))
        record = dict(components=dict(Storage=dict(storedItems={i:{} for i in range(76,90)})))
        self.assertEqual(saved_state(owner, default, record), 'closed')
        record['components']['Sprite'] = dict(state='open')
        self.assertIsNone(saved_state(owner, default, record))

    def test_tube_contents_and_ambiguous_container(self):
        layers = [dict(state='tarbacktube_empty',map=['openLayer','emptyLayer']),
                  dict(state='tarbacktube',map=['closedLayer'],visible=False)]
        default = dict(Storage={}, Sprite=dict(sprite=OWNERS[TUBE],layers=layers),
                       CMStorageVisualizer=dict(type='CMStorageVisualizer',storageClosed='closedLayer',
                                                storageOpen='openLayer',storageEmpty='emptyLayer'),
                       StorageFill=dict(contents=[dict(id='CMTarbackCigar')]))
        self.assertEqual(saved_state(TUBE,default,dict(components={})), 'tarbacktube')
        saved = dict(Storage=dict(storedItems={}),ContainerContainer=dict(containers=dict(storagebase=dict(ents=[]))))
        self.assertEqual(saved_state(TUBE,default,dict(components=saved)), 'tarbacktube_empty')
        saved['Storage']['storedItems'][123] = {}
        self.assertIsNone(saved_state(TUBE,default,dict(components=saved)))

    def test_bosenmori_matchboxes_stay_independent(self):
        model = self.models[BOX]
        items = [dict(id=u, prototype=BOX, modelId=model['id'], matchKind='exact',
                      position=[.5,.5,0], renderOffset=[0,0,.862], yaw=0) for u in (50124,50125)]
        records = {e['id']:dict(prototype=BOX, components={'Transform':{'parent':1}}) for e in items}
        apply(items, {model['id']:model}, {}, records, {BOX:{'Sprite':{'drawdepth':'Items'}}})
        self.assertEqual([e['position'] for e in items], [[.5,.5,0]]*2)
        a,b = sorted(e['renderOffset'][2] for e in items)
        self.assertEqual(a,.862)
        self.assertGreater(b-a,.11)
