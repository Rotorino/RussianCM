# CMU14 - regression for shorter unmasked plant lights and saved map overrides.
import base64
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from planet_charon_lamps import light_plants, sample, valid_lamp
from planet_glow_lighting import _saved_sources, light_water, light_terrain
from scene import read_map


class Grid:
    def resolve(self, uid):
        return 0., 0., 0., 1


def verify(folder):
    bush = 'RMCAlienBush1'
    pot = 'PottedPlantBioluminscent'
    defaults = {bush: {'PointLight': {'radius': 2, 'castShadows': False}},
                pot: {'PointLight': {'radius': 2, 'color': '#2cb2e8'}}}
    path = folder / 'plants.yml'
    path.write_text("""meta:
  format: 7
entities:
- proto: RMCAlienBush1
  entities:
  - uid: 1
  - uid: 2
    components:
    - type: PointLight
      enabled: false
- proto: PottedPlantBioluminscent
  entities:
  - uid: 3
  - uid: 4
    components:
    - type: PointLight
      radius: 3
  - uid: 5
    missingComponents:
    - PointLight
""", encoding='utf8')
    _, records = read_map(path)
    sources = _saved_sources(records, defaults, Grid(), set(), {1}, radial=True)
    row = sources[1, 0, 0]
    assert [(s['uid'], s['shadows']) for s in row] == [(1, False), (3, True)]
    assert not valid_lamp(bush, {'radius': 2, 'lightMask': 'ConeQuad'})
    assert not valid_lamp(pot, {'radius': 2, 'color': '#ffffff'})
    assert valid_lamp('CMPottedPlant20', {'radius': 2.5, 'color': '#00F4FFFF'})
    x = np.array([0., 1., 1.72, 1.74, 2.])
    s = np.minimum(1, np.hypot(1, x) / 2)
    blue = ((np.array([44, 178, 232])/255 + .055)/1.055)**2.4
    expected = ((1-s*s)**2 / (1+6.8*s))[:, None] * (1+blue)
    np.testing.assert_allclose(sample(sources, 1, x, 0.), expected, atol=1e-12)
    assert not sample(sources, 2, x, 0.).any()

    # Both source sheets use a 32px cell. The pot ends one row above the bush.
    for uid, prototype, foot in [(1, bush, 32), (3, pot, 31)]:
        key = 'CMU3DPlanet'+prototype
        model = dict(id=key, parts=[dict(min=[-.25, 0., 0.], max=[.25, .02, .25])])
        item = dict(id=uid, prototype=prototype, matchKind='exact', modelId=key)
        light_plants([item], {key: model}, Grid(), sources)
        field = item['glowshroomReceiver']
        assert field['sourceRects']['0'] == (8, foot-8, 24, foot)
        assert field['projection']['bottom'] == foot
        assert bool(field.get('animatedStrips')) == (prototype == bush)
        assert field['byIndex'] and field['radialRGB']

    # CMU14 - a directional shoreline has already selected its cardinal RSI.
    # Apply the remaining rotation once, while all three poses share the same field.
    proto = 'RMCEntityDesertWaterShallowEdge'
    key = 'CMU3D'+proto+'East'
    state = 'shallow_edge'
    frames = [dict(parts=[dict(label='shore', surface=str(i))]) for i in range(3)]
    model = dict(referencePrototype=proto, referenceState=state, spriteStates={state: dict(frames=frames)})
    shore = dict(prototype=proto, modelId=key, spriteState=state, id=12, matchKind='exact',
                 yaw=3*np.pi/4, renderYaw=np.pi/4)
    preview = dict(shore, matchKind='scenery-preview')
    changed = dict(shore, spriteState='other')
    source = dict(row[0], x=.875, y=-.125)
    light_water([shore, preview, changed], {key: model}, Grid(), {}, {(1, 0, -1): [source]}, None)
    assert 'glowshroomReceiver' not in preview and 'glowshroomReceiver' not in changed
    light = shore['glowshroomReceiver']
    assert light['animatedStrips'] and light['waterWaves'] and light['sourceRects']['shore'] == (0, 0, 32, 32)
    rgb = np.frombuffer(base64.b64decode(light['samples']), '<u2').reshape(32, 32, 3)
    yy, xx = np.mgrid[:32, :32]
    dx = (xx+yy-31)/(32*np.sqrt(2))-.875
    dy = (xx-yy)/(32*np.sqrt(2))+.125
    distance = np.minimum(1, np.sqrt(1+dx*dx+dy*dy)/2)
    dose = (1-distance**2)**2/(1+6.8*distance)
    np.testing.assert_allclose(rgb*light['peak']/65535, np.repeat(dose[..., None], 3, axis=2), atol=1e-6)

    # CMU14 - only a resolved vine pose may receive light. Keep the local
    # perimeter order on its four hanging faces when the whole mat rotates.
    vine = dict(id=23, prototype="CMVinesLight", matchKind="scenery-preview",
                randomSpriteState="light_1", modelId="CMU3DLightVines", yaw=np.pi/2)
    pending = dict(vine, randomSpriteState=None, matchKind="unmapped")
    mat = dict(referencePrototype="CMVinesLight", parts=[
        dict(label=label, min=[-.5, -.5, 0], max=[.5, .5, .1])
        for label in ("Twisted stems", "Raised leaves")])
    light_terrain([vine, pending], {vine["modelId"]: mat}, Grid(), {}, {(1, 0, -1): [source]}, None)
    assert "glowshroomReceiver" not in pending
    field = vine["glowshroomReceiver"]
    assert field["vine"] and field["byPart"]
    perimeter = field["wallEdges"]
    indices = np.arange(1024).reshape(32, 32)
    for i in range(4):
        np.testing.assert_array_equal(perimeter[f"Trailing vines {i}"], np.rot90(indices, -i)[-1])
    rgb = np.frombuffer(base64.b64decode(field["samples"]), "<u2").reshape(32, 32, 3)
    dx, dy = (yy-15.5)/32-.875, (xx-15.5)/32+.125
    distance = np.minimum(1, np.sqrt(1+dx*dx+dy*dy)/2)
    np.testing.assert_allclose(rgb[:, :, 0]*field["peak"]/65535,
                               (1-distance**2)**2/(1+6.8*distance), atol=1e-6)

    # CMU14 - map overrides select the resolved art even across prototype aliases.
    shrub = dict(id=24, prototype="StalkyBush01", matchKind="exact", modelId="bush", yaw=0)
    flower = dict(id=25, prototype="RMCFlowersy1", matchKind="exact", modelId="flower", yaw=0)
    preview = dict(shrub, matchKind="scenery-preview")
    shadow = dict(label="Ground shadow", surface="shadow", surfaceAxis="XY",
                  min=[-.5, -.5, 0], max=[.5, .5, .01])
    plants = {
        "bush": dict(referenceRsi="/Textures/Decals/Flora/flora_bushes.rsi", referenceState="bushg3",
                     parts=[dict(min=[-.25, 0, 0], max=[.25, .01, .5]), shadow]),
        "flower": dict(referenceRsi="Decals/Flora/flora_flowers.rsi", parts=[shadow]),
    }
    light_terrain([shrub, flower, preview], plants, Grid(), {}, {(1, 0, -1): [source]}, None)
    assert "glowshroomReceiver" not in preview
    bands = shrub["glowshroomReceiver"]
    assert bands["byIndex"] and bands["sourceRects"] == {"0": (8, 10, 24, 26), "1": (0, 0, 32, 32)}
    ground = flower["glowshroomReceiver"]
    assert ground["groundPlants"] and ground["sourceRects"]["Ground shadow"] == (0, 0, 32, 32)
    assert bands["samples"] == ground["samples"]

    # CMU14 - a light in a second bucket can still reach a tree crown.
    # The bottom of the opaque body excludes the translucent ground shadow.
    class TreeGrid:
        def resolve(self, uid):
            return 0., 3.9, 0., 1

    tree = dict(id=26, prototype="FloraTreeLarge", matchKind="scenery-preview",
                modelId="CMU3DBroadleafTreeLarge05", randomSpriteState="treelarge05", yaw=0)
    unresolved = dict(tree, randomSpriteState=None)
    pose = dict(id=tree["modelId"], referenceState="treelarge05",
                referenceRsi="Objects/Decoration/Flora/flora_treeslarge.rsi",
                parts=[dict(label="Ground shadow", surfaceAxis="XY"),
                       dict(min=[-.25, 0, 0], max=[.25, .01, .5])])
    lamp = dict(source, x=0., y=8.1)
    light_terrain([tree, unresolved], {pose["id"]: pose}, TreeGrid(), {}, {(1, 0, 2): [lamp]}, None)
    assert "glowshroomReceiver" not in unresolved
    field = tree["glowshroomReceiver"]
    assert field["sourceRects"] == {"0": (0, 0, 128, 160), "1": (56, 123, 72, 139)}
    rgb = np.frombuffer(base64.b64decode(field["samples"]), "<u2").reshape(160, 128, 3)
    assert rgb[0, 64].any() and not rgb[139, 64].any()


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        verify(Path(folder))
