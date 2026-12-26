# CMU14 - saved and timed fog preview support.
"""Run focused admission controls for the two saved Fort McNeil timed fog markers."""
from copy import deepcopy
from planet_fog_preview import CHILD, MARKER, preview_fog
from scene import finite_vector


def verify():
    defaults = {MARKER: {"Marker": {}, "RandomSpawner": {
        "type": "RandomSpawner", "prototypes": [CHILD], "chance": 1}},
        CHILD: {"Transform": {"anchored": True}, "Fog": {}, "TimedDespawn": {"lifetime": 900}}}
    records = {1: {"prototype": "", "components": {"MapGrid": {"chunks": {
        1: {"ind": "8,0", "x": 135, "y": 14}, 2: {"ind": "9,3", "x": 148, "y": 53}}}}}}
    for uid, pos in [(7914, "135.5,14.5"), (8269, "148.5,53.5")]:
        records[uid] = {"prototype": MARKER, "componentTypes": ["Transform"],
                        "components": {"Transform": {"parent": 1, "pos": pos}}}

    def run(rows, components=defaults, tile="Floor"):
        return preview_fog(rows, components, {}, finite_vector, {"tilemap": {1: tile}},
                           lambda chunk: [dict(chunk, palette=1)])

    result = run(records)
    assert set(result) == set(records)
    for uid in (7914, 8269):
        assert result[uid] == dict(records[uid], prototype=CHILD, fogMarker=MARKER)
        assert records[uid]["prototype"] == MARKER
    assert run(records, tile="Space") is records
    for key, value in [("rot", 1), ("pos", "135.8,14.5"), ("pos", "111.5,14.5")]:
        rows = deepcopy(records)
        rows[7914]["components"]["Transform"][key] = value
        assert run(rows)[7914]["prototype"] == MARKER
    for field in ("postMapInit", "missingComponents"):
        rows = deepcopy(records)
        rows[7914][field] = True
        assert run(rows)[7914]["prototype"] == MARKER
    for proto, component, field, value in [(CHILD, "TimedDespawn", "lifetime", 60),
                                            (CHILD, "Transform", "anchored", False),
                                            (MARKER, "RandomSpawner", "chance", .5)]:
        changed = deepcopy(defaults)
        changed[proto][component][field] = value
        assert run(records, changed) is records


if __name__ == "__main__":
    verify()
    print("Fort McNeil fog preview controls passed")
