# CMU14 - saved and timed fog preview support.
"""Headless preset and timer controls using the original inherited components."""
from planet_fog_snapshot import fog_snapshot


def verify(defaults):
    inverted = "CMUFogWall_distress_inverted30min"
    normal = "CMUFogWall45NotCF"
    generated = "RMCFogWall15"
    for proto, lifetime in [(inverted, 1200), (normal, 2700), (generated, 900)]:
        record = {"prototype": proto, "components": {}}
        for preset in (None, "DistressSignal", "CMDistressSignal", "ColonyFall"):
            deleted = ((proto == inverted and preset not in (None, "DistressSignal")) or
                       (proto == normal and preset == "ColonyFall"))
            for seconds in (0, lifetime - .01, lifetime, lifetime + 1):
                reason, fields = fog_snapshot(record, defaults, preset, seconds)
                if deleted:
                    assert reason == "fog_preset_removed"
                elif seconds >= lifetime:
                    assert reason == "fog_timer_expired"
                else:
                    assert reason is None and fields["fogLifetimeSeconds"] == lifetime
        assert fog_snapshot(dict(record, postMapInit=True), defaults, "ColonyFall", 5000) == (None, {})
        missing = dict(record, missingComponents=["TimedDespawn", "DestroyOnPreset"])
        assert fog_snapshot(missing, defaults, "ColonyFall", 5000) == (None, {})
    for proto in ("RMCFogWallPermanent", "CMUFogWallLamentWaterfallMist"):
        assert fog_snapshot({"prototype": proto}, defaults, "ColonyFall", 5000) == (None, {})


if __name__ == "__main__":
    import inventory
    from build_models import ROOT
    from planet_fog_snapshot import TIMED
    kinds, _, _ = inventory.load_prototypes(ROOT, include_art=False)
    resolver = inventory.Resolver(kinds["entity"])
    verify({uid: inventory.component_map(resolver.resolve(uid)) for uid in TIMED})
    print("Fog preset and timer controls passed")
