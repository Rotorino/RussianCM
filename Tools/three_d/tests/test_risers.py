import unittest

from gas_pipe_network import place_risers


class RiserPlacementTest(unittest.TestCase):
    def arrange(self, parent=1, kind="exact"):
        def item(uid, name, model):
            return dict(id=uid, prototype=name, modelId=model, matchKind="exact", position=[10.5,10.5,0])
        wire = item(1, "RMCCableHeavy", "CMU3DReduxRMCCableHeavy")
        pipe = item(2, "CMUPipeRiserUp", "CMU3DMapGasPipeFourwaySouth")
        pipe.update(gasPipeSleeves=[], geometryKey="sleeved", matchKind=kind)
        grate = item(3, "CMCatwalk", "CMU3DMetalCatwalk")
        group = [grate, pipe, wire]
        def parts(z):
            return [dict(min=[0,0,0], max=[1,1,z])]
        library = {e["modelId"]: dict(parts=parts(.081)) for e in group}
        records = {e["id"]: dict(components=dict(Transform=dict(parent=parent if e is pipe else 1)))
                   for e in group}
        place_risers(group, records, library, {"sleeved": parts(.15945)})
        return group

    def test_wire_pipe_grate(self):
        grate, pipe, wire = self.arrange()
        self.assertAlmostEqual(pipe["renderOffset"][2], .083)
        self.assertAlmostEqual(grate["renderOffset"][2], .24445)
        self.assertNotIn("renderOffset", wire)

    def test_unrelated_grid_or_fallback(self):
        for e in self.arrange(parent=2) + self.arrange(kind="fallback"):
            self.assertNotIn("renderOffset", e)
