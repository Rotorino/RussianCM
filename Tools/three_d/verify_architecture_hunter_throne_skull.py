"""Replay the throne-side donor skull at its proposed wall placement in both exported neighborhoods."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_hunter_gallery_trophies import prepare
from measure_architecture_hunter_gallery import source_points
from planet_placed_glb_check import placed_meshes

UID = 300669
THRONE = (301554, 301555)


def main(throne_dir, gallery_dir, output):
    _, rows, _, pixels, _, rear, front = prepare()
    target, = [r for r in rows if r['uid'] == UID]
    ref = target['prototype']
    donors = [r for r in rows if r['prototype'] != ref and r['state'] == target['state']
              and np.array_equal(rear[r['prototype']], rear[ref])
              and np.array_equal(front[r['prototype']], front[ref])]
    donor = donors[0]
    x, y = target['origin']
    dx, dy = target['offset']
    pivot = np.array([x + dx, 0, -y - target['wallRow']])
    mask = pixels[ref][:, :, 3].ravel() > 0
    points = source_points(0, dy, target['wallRow'])[mask]
    donor_pts = source_points(0, donor['offset'][1], donor['wallRow'])[mask]
    checks = []
    for mode in ('region', 'whole'):
        throne_file = throne_dir / (mode + '.glb')
        donor_file = gallery_dir / (Path(donor['path']).stem + '-' + mode + '.glb')
        hosts, trace = placed_meshes(throne_file)
        display, donor_trace = placed_meshes(donor_file)
        model = display[donor['uid']]
        tip, rgba = donor_trace(model, donor_pts, front=True, highest=True)
        back, _ = donor_trace(model, donor_pts, front=True, lowest=True)
        assert np.array_equal(rgba, pixels[ref].reshape(-1, 4)[mask])
        backs = []
        for h in target['hosts']:
            if h['uid'] not in hosts:
                continue
            host = hosts[h['uid']]
            delta = np.array(host['translation']) - pivot
            hull, _ = trace(host, points - delta[:2], front=True, highest=True)
            backs.append(hull + delta[2])
        hull = np.maximum.reduce(backs)
        hits = int(np.isclose(hull, back, atol=.00001).sum())
        throne_results = []
        for uid in THRONE:
            host = hosts[uid]
            delta = np.array(host['translation']) - pivot
            near, _ = trace(host, points - delta[:2], front=True, lowest=True)
            far, _ = trace(host, points - delta[:2], front=True, highest=True)
            near += delta[2]
            far += delta[2]
            overlap = np.minimum(tip, far) - np.maximum(back, near)
            throne_results.append(dict(uid=uid, projectedPixels=int(np.isfinite(near).sum()),
                                       obstructedPixels=int((far > tip).sum()), overlappingDepthSamples=int((overlap > .00001).sum())))
        checks.append(dict(mode=mode, hullContacts=hits, pixels=int(mask.sum()), throne=throne_results,
                           galleryHash=sha256(donor_file.read_bytes()).hexdigest(), throneHash=sha256(throne_file.read_bytes()).hexdigest()))
    assert checks[0]['throne'] == checks[1]['throne']
    report = dict(path=target['path'], uid=UID, donorPrototype=donor['prototype'], checks=checks,
                  note='Existing skull relief translated to the candidate wall elevation. Depth intervals and visibility sampled at each opaque pixel center.')
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print([(c['hullContacts'], c['throne']) for c in checks])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('throne_dir', 'gallery_dir', 'output'):
        p.add_argument(key, type=Path)
    main(**vars(p.parse_args()))
