"""Fit the unfinished shuttle computer to the shared hull face at its saved pivot."""
import math

from placement import vector

FRAME = 'CMU3DMapRMCComputerFrameUnfinished'
HULL = 'CMU3DShipHullRMCERTShuttleWallStandard20'


def apply(instances, records, variants):
    def anchor(e):
        return (records[e['id']]['components']['Transform'].get('parent'), tuple(e['position']),
                tuple(e.get('renderOffset', (0, 0, 0))))

    hulls = {anchor(e): e for e in instances if e.get('modelId') == HULL and e.get('matchKind') == 'exact'}
    if not hulls:
        return
    for frame in instances:
        if frame.get('modelId') != FRAME or frame.get('matchKind') != 'exact':
            continue
        hull = hulls.get(anchor(frame))
        if hull is None or abs(math.remainder(frame.get('renderYaw', frame['yaw']) -
                                              hull.get('renderYaw', hull['yaw']), math.tau)) > .00001:
            continue
        source = frame.get('geometryKey')
        if source not in variants:
            continue
        key = source + ':shuttle-hull-face'
        if key not in variants:
            parts = []
            for part in variants[source]:
                low, high = vector(part['min']), vector(part['max'])
                # Fit the rear casing to the hull's south face. The pilot seat
                # in the next cell leaves 0.21 tiles for the instrument panel.
                parts.append({**part, 'min': [low[0], -.502 + (low[1]-.25)*.375, low[2]],
                              'max': [high[0], -.502 + (high[1]-.25)*.375, high[2]]})
            variants[key] = parts
        frame['geometryKey'] = key
