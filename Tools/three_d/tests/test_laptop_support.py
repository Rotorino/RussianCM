"""CMU14 research laptops can sit on a safe without changing other items."""
import unittest
from placement import resolve_placements


class LaptopSupportTest(unittest.TestCase):
    def placement(self, dx=0, label="safe top", item="CMU3DMapResearchLaptop", host="exact"):
        parts = [dict(label=label, min=[-.38, -.32, .99], max=[.38, .32, 1.05])]
        models = [dict(id="CMU3DSecureSafe", parts=parts), dict(id=item, placement="surface",
                  parts=[dict(label="Rubber pad", min=[-.25, -.1, 0], max=[.25, .1, .1])])]
        instances = [dict(id=i, prototype=m["id"], modelId=m["id"], yaw=0,
                          matchKind="exact" if i else host, position=[75.5 + dx*i, -148.5, 0])
                     for i, m in enumerate(models)]
        resolve_placements(instances, models)
        return instances[1].get("renderOffset", [0, 0, 0])[2]

    def test_laptop_on_safe(self):
        self.assertAlmostEqual(self.placement(), 1.052)

    def test_other_positions_and_hosts(self):
        self.assertEqual(self.placement(dx=.25), 0)
        self.assertEqual(self.placement(label="lid removed"), 0)
        self.assertEqual(self.placement(item="CMU3DMapWrappedPresent"), 0)
        self.assertEqual(self.placement(host="inherited"), 0)
