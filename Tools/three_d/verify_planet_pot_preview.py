# CMU14 - source art and placement checks for planter previews.
"""Regression checks for marker identity, stock layer order and physical depth separation."""
from collections import defaultdict
from math import isclose

from planet_pot_preview import BASE, CM, LAST_ROW, matches
from placement import vector


def check(deck, models, seed):
    library = {m["id"]: m for m in models}
    sites = defaultdict(list)
    generated = set()
    for e in deck["instances"]:
        if not e.get("potMarker"):
            continue
        model = library[e["modelId"]]
        assert seed is not None and e["sceneryPreviewSeed"] == seed
        assert e["matchKind"] == "scenery-preview" and matches(e, model)
        assert not matches(dict(e, potSpawner=2), model)
        key = (e["potMarkerUid"], e["potSpawner"])
        assert key not in generated
        generated.add(key)
        sites[tuple(e["position"])].append(e)

    for stack in sites.values():
        stack.sort(key=lambda e: e["potOrder"])
        if len(stack) == 1:
            assert stack[0]["potMarker"] == BASE and stack[0]["potCount"] == 1
            assert "potDepthScale" not in stack[0]
            continue
        assert len(stack) in (2, 4)
        previous = float("inf")
        baseline = None
        for i, e in enumerate(stack):
            assert e["potMarker"] == CM and e["potOrder"] == i
            assert e["potCount"] == len(stack) and e["potSpawner"] == i % 2
            assert e["potMarkerUid"] == stack[i - i % 2]["potMarkerUid"]
            model = library[e["modelId"]]
            parts = model["parts"]
            x, y, z = e["renderOffset"]
            depth = e["potDepthScale"]
            assert 0 < depth and e.get("renderYaw", e["yaw"]) == 0
            near = y + depth * min(vector(p["min"])[1] for p in parts)
            far = y + depth * max(vector(p["max"])[1] for p in parts)
            assert -.22 <= near < far < previous and far <= .22
            previous = near
            source_top = z + (32 if e["prototype"] in LAST_ROW else 31) / 32
            if baseline is not None:
                assert isclose(source_top, baseline, abs_tol=1e-6)
            baseline = source_top
    return len(sites), len(generated)
