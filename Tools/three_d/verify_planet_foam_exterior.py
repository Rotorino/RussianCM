"""Compare the outermost painted foam faces in matched before/after Shiva exports."""
import argparse
import json
from pathlib import Path

import numpy as np

from planet_placed_glb_check import placed_meshes


def compare(before, after):
    rows = []
    for whole in (False, True):
        filename = f"ShivasSnowballMultiZ0-{whole}.glb"
        old, trace_old = placed_meshes(before / filename)
        new, trace_new = placed_meshes(after / filename)
        for uid in (13940, 13937, 13935, 13932, 13956, 13960):
            assert old[uid].get("translation") == new[uid].get("translation")
            for view in ("top", "front", "side", "oblique"):
                # The connected foam edge art extends beyond its own tile.
                y, x = np.mgrid[-64:64, -64:64]
                rays = np.column_stack((x.ravel()+.503, y.ravel()+.507)) / 32
                options = {} if view == "top" else {view: True}
                for extreme in ("highest", "lowest"):
                    options[extreme] = True
                    a, ca = trace_old(old[uid], rays, **options)
                    b, cb = trace_new(new[uid], rays, **options)
                    del options[extreme]
                    visible = np.isfinite(a) & np.isfinite(b)
                    rows.append(dict(whole=whole, uid=uid, view=view, extreme=extreme,
                        visible=int(visible.sum()),
                        silhouette=int(np.count_nonzero(np.isfinite(a) != np.isfinite(b))),
                        depth=int(np.count_nonzero(np.abs(a[visible]-b[visible]) > 1e-5)),
                        paint=int(np.count_nonzero(np.any(ca[visible] != cb[visible], axis=1)))))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("before", "after", "report"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    rows = compare(args.before, args.after)
    args.report.write_text(json.dumps(rows, indent=2))
    totals = {key: sum(row[key] for row in rows) for key in ("visible", "silhouette", "depth", "paint")}
    print(totals)
    assert not any(totals[key] for key in ("silhouette", "depth", "paint")), args.report
