# CMU14 - include incident plant light on saved grid decals.
"""Irradiance at the source texel centers of saved grid decals."""
import base64
from functools import lru_cache
import math
from urllib.parse import unquote

import numpy as np
from PIL import Image

from inventory import resource_path
from planet_glow_lighting import glow_color, receiver_light
from planet_charon_lamps import REACH, sample


def light_decals(instances, definitions, transforms, cones, lamps, mask_file, resources):
    @lru_cache(maxsize=256)
    def painted(url, w, h):
        source = resource_path(resources, unquote(url.removeprefix('/resources')))
        with Image.open(source) as sheet:
            return np.asarray(sheet.crop((0, 0, w, h)).convert('RGBA'))[:, :, 3] > 0

    roots = {}
    for item in instances:
        if 'decalGrid' not in item or item.get('modelId') not in definitions:
            continue
        grid = item['decalGrid']
        if grid not in roots:
            roots[grid] = transforms.resolve(grid)[3]
        root = roots[grid]
        art = definitions[item['modelId']]
        w, h = art['size']
        x, y = item['position'][:2]
        radius = math.hypot(w, h)/64
        reach = radius + REACH
        if not any(math.hypot(src['x']-x, src['y']-y) < bound
                   for i in range(math.floor((x-reach)/4), math.floor((x+reach)/4)+1)
                   for j in range(math.floor((y-reach)/4), math.floor((y+reach)/4)+1)
                   for bucket, bound in ((cones, radius+.75), (lamps, reach))
                   for src in bucket.get((root, i, j), ())):
            continue
        yaw = item['yaw']
        if art['snapCardinals']:
            yaw -= math.floor(item['decalOwnerYaw']/(math.pi/2)+.5)*(math.pi/2)
        c, s = math.cos(yaw), math.sin(yaw)
        yy, xx = np.nonzero(painted(art['textureUrl'], w, h))
        if not len(xx):
            continue
        u, v = (xx+.5-w/2)/32, (h/2-yy-.5)/32
        wx, wy = x+c*u-s*v, y+s*u+c*v
        dose = sample(lamps, root, wx, wy)
        if cones:
            dose += receiver_light(cones, root, wx, wy, mask_file)[:, None]*glow_color()
        peak = float(dose.max())
        if peak <= 0:
            continue
        field = np.zeros((h, w, 3), dtype='<u2')
        field[yy, xx] = np.rint(dose*(65535/peak)).astype('<u2')
        item['decalLight'] = dict(width=w, height=h, peak=peak, radialRGB=True,
                                  sourceRects={'decal': [0, 0, w, h]},
                                  samples=base64.b64encode(field.tobytes()).decode())


# CMU14 - generated splatters rotate at arbitrary angles. Avoid the fixed-point
# affine approximation at texel boundaries for both their art and incident light.
# CMU14 - retain the exact center for oblique saved art and its incident light.
# CMU14 prior: def rotate_decal(image, degrees, item):
def rotate_decal(image, degrees, item, offset=(0, 0)):
    # CMU14 prior: if not item.get("decalMarker") or degrees % 90 == 0:
    if degrees % 90 == 0:
        return image.rotate(degrees, expand=True, resample=Image.Resampling.NEAREST)
    angle = math.radians(degrees)
    c, s = math.cos(angle), math.sin(angle)
    w, h = image.size
    # CMU14 prior: half_x = math.ceil((w*abs(c) + h*abs(s))/2)
    # CMU14 prior: half_y = math.ceil((h*abs(c) + w*abs(s))/2)
    half_x = math.ceil((w*abs(c) + h*abs(s))/2 + abs(offset[0]))
    half_y = math.ceil((h*abs(c) + w*abs(s))/2 + abs(offset[1]))
    y, x = np.ogrid[-half_y:half_y, -half_x:half_x]
    # CMU14 prior: x, y = x+.5, y+.5
    x, y = x+.5-offset[0], y+.5-offset[1]
    u = np.floor(c*x - s*y + w/2).astype(int)
    v = np.floor(s*x + c*y + h/2).astype(int)
    inside = (u>=0) & (v>=0) & (u<w) & (v<h)
    source = np.asarray(image)
    result = np.zeros((*u.shape, *source.shape[2:]), dtype=source.dtype)
    result[inside] = source[v[inside], u[inside]]
    return Image.fromarray(result)


# CMU14 prior: def transformed_light(item, scale, degrees):
def transformed_light(item, scale, degrees, offset=(0, 0)):
    light = item.get('decalLight')
    if not light:
        return None
    w, h = light['width'], light['height']
    field = np.frombuffer(base64.b64decode(light['samples']), '<u2').reshape(h, w, 3)
    field = field.astype(np.float32) * (light['peak']/65535)
    if scale == 1 and not degrees:
        return field
    channels = []
    for channel in range(3):
        image = Image.fromarray(field[:, :, channel])
        image = image.resize((w*scale, h*scale), Image.Resampling.NEAREST)
        # CMU14 prior: channels.append(np.asarray(image.rotate(degrees, expand=True, resample=Image.Resampling.NEAREST)))
        # CMU14 prior: channels.append(np.asarray(rotate_decal(image, degrees, item)))
        channels.append(np.asarray(rotate_decal(image, degrees, item, offset)))
    return np.stack(channels, axis=-1)
