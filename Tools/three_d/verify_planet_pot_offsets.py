"""Exercise the pot pivot, shelf lookup and adjacent-wall fit without a world build."""
import copy
import math

from placement import resolve_placements
from planet_pot_offsets import fit_pots, POTS


def check():
    for uid, mid in POTS.items():
        pot = dict(id=mid, placement="surface",
                   parts=[dict(label="base", min=[-.12, -.12, 0], max=[.12, .12, .25]),
                          dict(label="crown", min=[-.4, -.2, .25], max=[.4, .2, 1])])
        table = dict(id="Shelf", supportSurface="ledge",
                     parts=[dict(label="ledge", min=[.15, -.15, .58], max=[.35, .15, .6])])
        models = [pot, table]
        library = {m["id"]: m for m in models}
        for parent, offset in ((1, "0.25,0.3"), (2, "0.25,0.3"), (1, "0,0.3"), (1, None)):
            entry = dict(id=3, prototype=uid, modelId=mid, matchKind="exact", position=[0, 0, 0], yaw=0)
            shelf = dict(id=4, prototype="Shelf", modelId="Shelf", matchKind="exact", position=[0, 0, 0], yaw=0)
            wall = dict(id=5, prototype="CMWallSolaris", modelId=None, matchKind="missing", position=[1, 0, 0], yaw=0)
            records = {e["id"]: dict(prototype=e["prototype"], components=dict(Transform=dict(parent=1)))
                       for e in (entry, shelf, wall)}
            records[5]["components"]["Transform"]["parent"] = parent
            if offset:
                records[3]["components"]["Sprite"] = dict(type="Sprite", offset=offset)
            variants = {}
            original = copy.deepcopy(pot)
            fit_pots([entry, shelf, wall], library, records, variants)
            resolve_placements([entry, shelf], models, variants, records=records)
            assert entry["position"] == [0, 0, 0] and pot == original
            if offset == "0.25,0.3":
                assert entry["support"]["entity"] == 4 and entry["support"]["height"] == .6
                assert entry["renderOffset"] == [.25, 0, .602]
                if parent == 1:
                    base, crown = variants[entry["geometryKey"]]
                    assert base == pot["parts"][0] and math.isclose(crown["max"][0], .248)
                else:
                    assert not variants
            else:
                assert not entry.get("support") and "materialOffset" not in entry and not variants
    print(f"{len(POTS)*4} pot controls passed")


if __name__ == "__main__":
    check()
