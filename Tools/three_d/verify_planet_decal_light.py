# CMU14 - include incident plant light on saved grid decals.
"""Regression for rotated, overlapping saved grid decals under a Charon lamp."""
from io import BytesIO
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import zlib

import numpy as np
from PIL import Image

from planet_decal_light import light_decals
from planet_portable_decals import bake_decals


class IdentityGrid:
    def resolve(self, grid):
        return 0, 0, 0, grid


def verify(root):
    directory = root/'Resources/Textures'
    directory.mkdir(parents=True)
    image = Image.new('RGBA', (32, 32), (255, 255, 255, 128))
    image.save(directory/'test.png')
    art = {'decal:test': dict(textureUrl='/resources/Textures/test.png', size=[32, 32], snapCardinals=False)}
    layers = [dict(id=-i, modelId='decal:test', decalCoordinates=[1, 1], decalGrid=1, decalOwnerYaw=0,
                   decalTint=color, decalZIndex=0, decalIndex=[0, 0, i], position=[1.5, 1.5, 0], yaw=yaw)
              for i, color, yaw in [(2, '#0000FF', math.pi/2), (1, '#FF0000', 0)]]
    lamp = dict(x=1.25, y=1.75, energy=1, color='#00f4ff', edges=())
    unrelated = dict(layers[0], decalGrid=2)
    light_decals(layers + [unrelated], art, IdentityGrid(), {}, {(1, 0, 0): [lamp]}, None, root)
    assert 'decalLight' not in unrelated
    for scale in (1, 4):
        # A subpixel placement elsewhere on this plane selects the high-resolution bake.
        selected = layers if scale == 1 else layers + [dict(unrelated, id=-3, decalGrid=1,
                                                           decalCoordinates=[9.01, 1], position=[9.51, 1.5, 0])]
        batch, = [b for b in bake_decals(selected, art, root) if -1 in b['ids']]
        assert batch['ids'] == [-1, -2]
        with Image.open(BytesIO(batch['png'])) as paint:
            assert paint.size == (32*scale, 32*scale)
            assert paint.getpixel((0, 0)) == (85, 0, 170, 192)
        actual = np.frombuffer(zlib.decompress(batch['incident']), np.float32).reshape(32*scale, 32*scale, 3)
        yy, xx = np.mgrid[:32, :32]
        d2 = (1+(xx+.5)/32-lamp['x'])**2 + (2-(yy+.5)/32-lamp['y'])**2
        ratio = (1+d2)/2.5**2
        expected = (1-ratio)**2/(1+6.8*np.sqrt(ratio))
        assert np.allclose(actual[:, :, 2], expected.repeat(scale, 0).repeat(scale, 1), atol=4e-6)
        assert not np.any(actual[:, :, 0])


# CMU14 - check signed subpixel centers against a direct inverse world transform.
def verify_oblique(root):
    directory = root / "Resources/Textures"
    y, x = np.indices((32, 32))
    source = np.stack((x*8, y*8, x+y, 255-x*3), axis=-1).astype(np.uint8)
    Image.fromarray(source).save(directory / "gradient.png")
    art = {"decal:test": dict(textureUrl="/resources/Textures/gradient.png", size=[32, 32], snapCardinals=False)}
    # Solaris scorch 2398, then the same offset crossing two eight-tile boundaries.
    scorch = 3.669034481048584
    cases = [(178.40907, -47.65062, scorch), (-8.59093, 7.34938, scorch)]
    # At 40 degrees the expanded frame has an odd radius for these fractional offsets.
    cases.extend((11+delta/128, 9+delta/128, math.radians(40)) for delta in (-.5, -.49, .49, .5))
    for left, bottom, angle in cases:
        cx, cy = left+.5, bottom+.5
        item = dict(id=-1, modelId="decal:test", decalCoordinates=[left, bottom], decalGrid=1,
                    decalOwnerYaw=0, decalTint="#FFFFFF", decalZIndex=0, decalIndex=[0, 0, 2398],
                    position=[cx, cy, 0], yaw=angle, savedDecalId=2398)
        lamp = dict(x=cx-.25, y=cy+.25, energy=1, color="#00f4ff", edges=())
        lamps = {(1, math.floor(lamp["x"]/4), math.floor(lamp["y"]/4)): [lamp]}
        light_decals([item], art, IdentityGrid(), {}, lamps, None, root)
        batches = bake_decals([item], art, root)
        if left < 0:
            assert len(batches) == 4
        seen = 0
        for batch in batches:
            with Image.open(BytesIO(batch["png"])) as paint:
                rgba = np.asarray(paint)
            h, w = rgba.shape[:2]
            by, bx = np.indices((h, w))
            world = (batch["position"][0] + (bx+.5-w/2)/128 - cx +
                     1j*(batch["position"][1] - (by+.5-h/2)/128 - cy))
            local = world*np.exp(-1j*angle)
            u = np.floor(16+32*local.real).astype(int)
            v = np.floor(16-32*local.imag).astype(int)
            inside = (u >= 0) & (u < 32) & (v >= 0) & (v < 32)
            seen += inside.sum()
            assert np.array_equal(rgba[inside], source[v[inside], u[inside]])
            assert not rgba[~inside, 3].any()
            lit = np.frombuffer(zlib.decompress(batch["incident"]), np.float32).reshape(h, w, 3)
            texels = ((u[inside]-15.5) + 1j*(15.5-v[inside]))*np.exp(1j*angle)/32
            ratio = (1+abs(texels+.25-.25j)**2)/2.5**2
            expected = (1-ratio)**2/(1+6.8*np.sqrt(ratio))
            assert np.allclose(lit[inside, 2], expected, atol=4e-6)
            assert not lit[~inside].any()
        assert 16360 < seen < 16410


if __name__ == '__main__':
    with TemporaryDirectory() as directory:
        verify(Path(directory))
        # CMU14 - include angled saved art and light across page boundaries.
        verify_oblique(Path(directory))
