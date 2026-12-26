# CMU14 - saved and timed fog preview support.
"""Offline fog snapshots. The connected server owns preset removal and expiry."""
from math import isfinite

TIMED = frozenset(("CMUFogWall_distress_inverted30min", "CMUFogWall45NotCF",
                   "RMCFogWall15", "RMCFogWall25"))


def fog_snapshot(record, defaults, preset, elapsed):
    """Return the exclusion reason and metadata for a surviving timed wall."""
    uid = record["prototype"]
    if uid not in TIMED or record.get("postMapInit"):
        return None, {}
    missing = record.get("missingComponents", ())
    source = defaults.get(uid, {})
    saved = record["components"]
    fields = {}
    if preset is not None and "DestroyOnPreset" not in missing:
        rule = {**source.get("DestroyOnPreset", {}), **saved.get("DestroyOnPreset", {})}
        if rule:
            matches = preset == rule.get("preset") or preset in rule.get("presets", ())
            if matches != rule.get("inverted", False):
                return "fog_preset_removed", {}
            fields["fogPreviewPreset"] = preset
    if "TimedDespawn" not in missing:
        timer = {**source.get("TimedDespawn", {}), **saved.get("TimedDespawn", {})}
        lifetime = timer.get("lifetime")
        if isinstance(lifetime, (float, int)) and isfinite(lifetime):
            if elapsed >= lifetime:
                return "fog_timer_expired", {}
            fields.update(fogLifetimeSeconds=lifetime, fogPreviewSeconds=elapsed)
    return None, fields
