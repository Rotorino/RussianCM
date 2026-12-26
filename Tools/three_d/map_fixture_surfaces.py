"""CMU14: reserve stable fixture surface slots and export source pixel crops."""
from io import BytesIO

import yaml

import build_models as bm
import surfaces


class FixtureSurfaces:
    def __init__(self, batch, first, last, check, *, reuse_crops=False):
        # CMU14 reserved extension for the sealed shipping cases.
        # CMU14 prior: if not 36864 <= first <= last <= min(53247, surfaces.MAX_SURFACES):
        sealed = batch == 'SealedCases' and 54382 <= first <= last <= min(54400, surfaces.MAX_SURFACES)
        if not sealed and not 36864 <= first <= last <= min(53247, surfaces.MAX_SURFACES):
            raise ValueError('Fixture surface range is outside the assigned atlas partition')
        self.batch, self.check = batch, check
        self.art = bm.WORLD_SOURCE / f'cmu_map_{batch.lower()}_surfaces.yml'
        self.texture_root = f'/Textures/CMU14/ThreeD/MapFixtures/{batch}'
        self.textures = bm.ROOT / 'Content.CMU/Resources' / self.texture_root.lstrip('/')
        self.entries = {}
        self._reused_crops = {} if reuse_crops else None
        self.used = {}
        self.previous = {}
        for path in bm.SOURCE.rglob('*.yml'):
            data = path.read_bytes()
            if b'cmu3DSurface' not in data:
                continue
            for entry in yaml.load(data, Loader=yaml.CSafeLoader):
                if entry.get('type') != 'cmu3DSurface':
                    continue
                index = entry['atlasIndex']
                if index in self.used:
                    raise ValueError(f'Atlas index {index} used by both {self.used[index]} and {entry["id"]}')
                self.used[index] = entry['id']
                if path == self.art:
                    self.previous[entry['id']] = index
        self.free = (i for i in range(first, last+1) if i not in self.used)
        if not check:
            self.textures.mkdir(exist_ok=True, parents=True)

    def crop(self, name, image, rect):
        uid = 'CMU3DMap' + self.batch + name
        pixels = image.crop(rect)
        if not pixels.getbbox():
            raise ValueError(f'Empty source crop: {uid}')
        if self._reused_crops is not None:
            key = pixels.size, pixels.tobytes()
            if key in self._reused_crops:
                return self._reused_crops[key]
            self._reused_crops[key] = uid
        if uid not in self.entries:
            index = self.previous.get(uid)
            if index is None:
                index = next(self.free)
            self.entries[uid] = dict(type='cmu3DSurface', id=uid, atlasIndex=index,
                                     texture=f'{self.texture_root}/{uid}.png')
        stream = BytesIO()
        pixels.save(stream, format='PNG')
        path = self.textures / (uid + '.png')
        if self.check:
            assert path.read_bytes() == stream.getvalue(), uid
        else:
            path.write_bytes(stream.getvalue())
        return uid

    def finish(self):
        if set(self.previous) - self.entries.keys():
            raise ValueError('Review previously allocated surfaces before removing their slots')
        document = yaml.safe_dump(list(self.entries.values()), sort_keys=False).encode()
        if self.check:
            assert self.art.read_bytes() == document, self.art
        else:
            self.art.write_bytes(document)
        surfaces.load_surfaces.cache_clear()

def cable_relief(pool, name, pixels, field, sections):
    """Extrude the labeled areas of a 32px cable print, preserving its bends and holes."""
    import numpy as np
    from PIL import Image
    from author_cash_cutlery import rectangles
    from author_loose_tools import box

    assert pixels.shape == (32,32,4) and field.shape == (32,32)
    opaque = pixels[:,:,3] > 0
    parts = []
    rebuilt = np.zeros_like(pixels)
    for key,(label,height) in enumerate(sections,1):
        selected = opaque & (field == key)
        if not selected.any():
            continue
        colors = pixels[selected,:3]
        color = colors[np.argsort(colors.sum(axis=1))[len(colors)//2]]
        for rect,_ in rectangles(selected):
            parts.append(box(label,rect,0,height-.001,'#%02X%02X%02X'%tuple(color)))
        layer = np.zeros_like(pixels)
        layer[selected] = pixels[selected]
        rebuilt[selected] = pixels[selected]
        finish = Image.fromarray(layer)
        rect = finish.getbbox()
        ink = pool.crop(name+'Region'+str(key),finish,rect)
        parts.append(box(label+' finish',rect,height-.001,height,'#FFFFFF',ink))
    assert np.array_equal(rebuilt[:,:,3],pixels[:,:,3]) and np.array_equal(rebuilt[opaque],pixels[opaque])
    return parts

def verify_top_projection(pool, parts, pixels, label):
    import numpy as np
    from PIL import Image

    height, width = pixels.shape[:2]
    projection = Image.new('RGBA', (width,height))
    for part in sorted(parts, key=lambda entry: entry['max'][2]):
        low, high = part['min'], part['max']
        rect = (round(width/2+32*low[0]), round(height/2-32*high[1]),
                round(width/2+32*high[0]), round(height/2-32*low[1]))
        if 'surface' in part:
            with Image.open(pool.textures / (part['surface']+'.png')) as face:
                assert face.size == (rect[2]-rect[0], rect[3]-rect[1])
                projection.alpha_composite(face, rect[:2])
        else:
            projection.paste(part['color'], rect)
    actual = np.asarray(projection)
    opaque = pixels[:,:,3] > 0
    assert np.array_equal(actual[:,:,3], pixels[:,:,3]) and np.array_equal(actual[opaque], pixels[opaque]), label
