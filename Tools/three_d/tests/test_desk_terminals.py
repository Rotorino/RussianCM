"""Check the four directions of the corporate research terminal."""
import unittest

from author_map_desk_terminals import FAMILIES, MODEL
from inventory import load_yaml


class DeskTerminalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {m['id']:m for p in (MODEL,)
                       for m in load_yaml(p.read_bytes())}

    def test_shared_source(self):
        stock = {m['id']:m for m in load_yaml(MODEL.with_name('garrison_console_variants.yml').read_bytes())}
        for family,owners in FAMILIES.items():
            root = self.library['CMU3DMapDesk'+family+'South']
            self.assertEqual(root['sourcePrototypes'],owners)
            for direction,uid in enumerate(root['directionalModels']):
                pose = self.library[uid]
                self.assertEqual(pose['referenceDirection'],direction)
                self.assertEqual(pose['spriteStates'],stock[uid.replace('CMU3DMapDesk','CMU3D')]['spriteStates'])

    def test_corporate_research_owns_one_pose(self):
        root = self.library['CMU3DMapDeskResearchTerminalSouth']
        self.assertEqual(len(self.library), 4)
        self.assertEqual(set(root['directionalModels']), set(self.library))
        self.assertEqual([source for pose in self.library.values() for source in pose['sourcePrototypes']],
                         ['CMUResearchDataTerminalCorporate'])
        for pose in self.library.values():
            self.assertEqual(pose['placement'], 'surface')
            self.assertEqual(pose['referenceState'], 'research')
