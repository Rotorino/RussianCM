"""Carve the mapped warrior statues from their front and profile RSI drawings."""
import numpy as np

from author_planet_terrain_flora import patch, vec

# RSI order is south, north, east, west. Profile is the view from the
# positive local X side when the selected drawing is on the south face.
PROFILE = (3, 2, 0, 1)
OPPOSITE = (1, 0, 3, 2)


def runs(mask):
    indices = np.flatnonzero(mask)
    return [group for group in np.split(indices, np.flatnonzero(np.diff(indices) != 1)+1) if group.size]


def carved_volume(front, profile):
    volume = np.zeros((32, 32, 32), bool)  # Sprite row, local Y, local X
    for row in range(32):
        across = runs(front[row, :, 3] != 0)
        along = runs(profile[row, :, 3] != 0)
        if not across or not along:
            continue
        for a, xs in enumerate(across):
            for b, ys in enumerate(along):
                # Below the waist, match the two legs and any staff in
                # projection. A Cartesian product would duplicate each foot.
                if row >= 20 and len(across) > 1 and len(along) > 1:
                    if a * len(along) >= (b+1) * len(across) or b * len(across) >= (a+1) * len(along):
                        continue
                volume[row][np.ix_(ys, xs)] = True
    assert np.array_equal(volume.any(axis=1), front[:, :, 3] != 0)
    assert np.array_equal(volume.any(axis=2), profile[:, :, 3] != 0)
    return volume


def stone_blocks(volume, front):
    remaining = volume.copy()
    for row, y, x in np.argwhere(volume):
        if not remaining[row, y, x]:
            continue
        right, back, bottom = x+1, y+1, row+1
        while right < 32 and remaining[row, y, right]:
            right += 1
        while back < 32 and remaining[row, back, x:right].all():
            back += 1
        while bottom < 32 and remaining[bottom, y:back, x:right].all():
            bottom += 1
        remaining[row:bottom, y:back, x:right] = False
        color = front[(row+bottom-1)//2, (x+right-1)//2, :3]
        yield dict(label="Carved stone", min=vec((x/32-.5, y/32-.5, 1-bottom/32)),
                   max=vec((right/32-.5, back/32-.5, 1-row/32)), color="#"+bytes(color).hex().upper())


def shape(frames, direction, register):
    front = frames[direction]
    side = frames[PROFILE[direction]]
    volume = carved_volume(front, side)
    parts = list(stone_blocks(volume, front))
    for label, data, axis, low, image, fallback in (
        ("Face", volume, 1, True, front, front),
        ("Back", volume, 1, False, frames[OPPOSITE[direction]][:, ::-1], front),
        ("Right", volume, 2, False, side, side),
        ("Left", volume, 2, True, frames[OPPOSITE[PROFILE[direction]]][:, ::-1], side),
    ):
        visible = data.any(axis=axis)
        planes = data.argmax(axis=axis) if low else 32 - np.flip(data, axis=axis).argmax(axis=axis)
        for depth in np.unique(planes[visible]):
            mask = visible & (planes == depth)
            ys, xs = np.where(mask)
            l, t, r, b = xs.min(), ys.min(), xs.max()+1, ys.max()+1
            paint = np.where((image[:, :, 3] != 0)[:, :, None], image, fallback).copy()
            paint[~mask] = 0
            skin = paint[t:b, l:r]
            near = depth/32-.5 - (.0005 if low else 0)
            far = near + .0005
            if axis == 1:
                part = patch(label, (l/32-.5, near, 1-b/32), (r/32-.5, far, 1-t/32),
                             register(skin), "XZ", "#FFFFFF")
            else:
                part = patch(label, (near, l/32-.5, 1-b/32), (far, r/32-.5, 1-t/32),
                             register(skin[:, ::-1]), "YZ", "#FFFFFF")
            parts.append(part)
    assert len(parts) <= 128
    return parts
