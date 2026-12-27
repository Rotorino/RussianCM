# Cinematic lighting V5

New clients use High with adaptive quality enabled. Saved settings, including Off, take
precedence. Use Options → Graphics, or change
`cmu.lighting.cinematic_quality` in the client console. Saving a different preset recreates
the viewport resources. People who used the experimental V4 values should reselect their preset.

| Value | Preset | Extra lighting | Source limit | Beams |
| --- | --- | --- | ---: | ---: |
| 0 | Off | Original renderer | 0 | 0 |
| 1 | Low | Emissive layers and bloom | 16 | 0 |
| 2 | Medium | Low plus local light | 24 | 0 |
| 3 | High | Medium plus surface response, projected shadows and air scattering | 40 | 6 |
| 4 | Ultra (experimental) | More samples, lights and larger occlusion budgets | 64 | 12 |

## How the image is made

- The opted-in main viewport selects visible sprites and eligible point lights. The normal
  visibility, power, parent, container and map checks remain active. Secondary views and eyes
  with lighting disabled bypass the overlay. The shaders use the viewport FOV map.
- The live RSI layer and its authored crop locate the glowing element. The native point light,
  including any offset, still determines the occlusion polygon. The floor highlight is projected
  down the screen from the luminous element. A nearby door can clip the highlight without
  steering it. This is a screen-space approximation of emitter reflections. It does not trace
  scene geometry or duplicate actor sprites.
- High and Ultra union eligible casters' sprite layers in padded atlas cells.
  Opaque helper layers on actors and upright poles, blank layers, shader parameter copies and
  white placeholders do not provide silhouette coverage. Gear layers cannot add darkness
  repeatedly. A private cell follows the entity across camera pans and source reordering.
  Texture, transform, frame rectangle and corner probes identify each contributing layer.
  Only changed cells are erased and repainted. An unused cell cannot be sampled and its next
  occupant starts with a clear. A new target or map invalidates the entire atlas. Diagnostic
  views show screen-space masks, never the private atlas cells.
- Each eligible light projects the caster away from the source. The shadow has a
  sharper contact edge, then a wider penumbra. Apparent lamp width depends on its luminous
  axis, span, profile and distance. Light sharing accounts for linear RGB luminance, energy
  and range. Even lamps beyond the per-object projection budget contribute fill. Shadow
  attenuation is neutral. A wall can shorten a projection without rescaling the
  body. Native FOV, light masks and the floor mask still clip the result. A freestanding
  traffic signal uses its world pivot despite its off-centre artwork. Grounded bodies and
  dropped items use short offsets without rotating the silhouette.
- V5.10 keeps a silhouette per eligible object. There is no distance ranking, shared
  sprite layer allowance or contact-only overflow. Pages of 128 cells (80 × 80 RGBA8,
  3.125 MiB each) are added independently. Surplus pages retire after 180 consecutive
  rendered frames below capacity. Map and viewport changes release the extra pages.
  Platforms, cloaked characters, contained sprites, floor coverings and active occluders
  are excluded as casters. Without a usable light there is only ambient contact.
- A spatial index locates nearby lights in four-tile bins. A stable slot per lamp keeps
  cached projections valid across source reordering. High evaluates up to three strongest
  projections per object, Ultra up to four. Each preset's global light budget still applies.
  A full pass redraws visibility, shadow masks and receiving surfaces every frame.
- Common loose sprites share a draw per atlas page and lamp. Matching solid models share
  a draw per lamp across all pages. Vertex data preserves individual origins, directions,
  strengths, penumbrae and clipping distances. A single lamp casts the union of a model's
  parts. In sparse scenes the same shapes use individual draws.
- Ambient contact remains under a sprite even with no local lamps. In that case the
  normal view skips the radiance, bloom and reflection passes. The contact pass runs after
  floor coverings and before bodies. Over a gap only opaque pixels of carpet or grating
  receive shading. On solid floors the material mask covers the tile once.
- The renderer models upright drums as cylinders, tanks and crates as boxes and barriers as
  separate supports and crossbars. Furniture uses up to eight parts of its tactical map
  model, rotated in quarter turns around the tile centre. Each light casts the union of
  those parts once. A raised slab casts a translated polygon. Only the supports touch
  the floor. Vehicle hulls, tracks, tyres and cabins rotate in chassis space. Shape and
  height are approximate. A vehicle's primary turret rotates independently. Its longest
  mounted barrel follows the weapon offset. Smaller secondary weapons share that silhouette.
  Flat gear and unknown props use a sampled extrusion of their sprite alpha. Standing
  bodies use a depth estimate per body section and visible equipment layer. Prone bodies
  have a shorter projection. The scene remains a 2.5D approximation of the current sprites.
- The nearest-filtered RGBA8 body target stores the frontmost silhouette ID and approximate
  height, one pixel per viewport pixel on High and Ultra. This costs 4.92 MiB at 1344 × 960.
  Receiver order follows draw depth, render order, screen bottom and entity ID. Alpha gaps
  stay open. The R and B bytes store a 16-bit global slot code. Zero means ground. Above
  65,535 simultaneous slots, codes wrap and unrelated surfaces can be treated as the
  caster itself. Subpixel offsets follow the sprite grid without invalidating world projections.
- Only geometry above the receiving surface casts onto it. For an upright character the
  sampled height also accounts for the receiver's elevation. The emitting sprite and caster
  cannot shade themselves. Contact darkening is restricted to the floor. The final pass
  attenuates the visible object before adding lens glow, including on a grate above a gap.
  This is a screen-space estimate. Tabletops have one height, while upright sprites rise
  from the base to the top. Overlapping casts from distinct objects accumulate up to a cap.
  The gameplay occlusion and light radius stay unchanged.
- Moving the camera does not change a stationary object's projected shape. The renderer
  recomputes light selection and reach when the pose or occlusion geometry changes, or a
  light in range changes. Source masks and FOV are applied on every frame.
  Adjacent floor tiles with matching material parameters share a strip. Only a single grid
  without dynamic overlays can reuse a complete material mask, after checking all visible
  strips and the exact target transform. Reflections still sample the current scene.
- Multi-tile hulls follow the current layer direction and rotation strategy. Their footprint
  stays parallel to the vehicle. Low animals and loose items cast short shadows even after
  physics puts them to sleep. A footprint samples the strip between the sprite and its shadow.
- Light mesh vertices snap in world space. Camera movement translates the mesh as a whole
  and the cached geometry survives a pan without zoom or rotation. Near a wall end
  the receiver can shrink to the stripe without granting bloom through the opposite face.
  Visible lamp intensity ramps up with angular clearance at a corner. Power loss still
  removes the source immediately.
- Materials are inherited from tile definitions. Missing material data gives zero specular
  response. Current puddle and floor-water sprite alpha limit the wet mask. Water's native
  submersion shader samples the same response. The water reflection pass runs below carpets and actors.
- Asphalt uses the colony rain intensity and the weather system's tile exposure, including
  shelter. Exposed asphalt dries gradually. A shared texture accumulates visible smoke
  layers and marks exposed ground. Beams integrate optical depth through overlapping clouds.
  The texture is rebuilt for the current viewport. Neutral fixtures in selected
  medical, industrial and crew areas get a palette accent. Saturated alarm colours are retained.
- Clear outdoor air has sparse drifting motes within 1.8 metres of a lamp and a faint
  glow close to the bulb. Reduced motion freezes the motes. Weather, room density and
  smoke can add scattering independently.
- Streetlights use a crop of the luminous head. Landing lights illuminate the pad on
  all sides and receive changes to the existing server light's enabled state and energy.
- Existing client light systems drive flickering fixtures, alert rotation and explosion
  lifetimes. Projected point lights already present on the receiving Z level add diffuse
  light. The renderer never scans another level. Reduced motion and disabled flashing suppress
  additional combat and beacon flashes.
- Rifle flashes and launcher exhaust use the tracked barrel angle. A launcher has a
  forward spark and a separate rear jet behind the tracked shooter. Their visibility is tested individually after
  the muzzle passes the native visibility check. Smoke and reflections follow the jet
  footprint. Explosion brightness follows the existing point light's energy curve.
- Near a budget cutoff, the score of the first excluded candidate sets the taper for the
  weakest lights and beams. Displays receive a higher score because they have no native
  light to fall back on. Adaptive source limits and scattering blend over roughly 250 ms.
- Occlusion meshes reuse exact local edge sets when the viewport geometry changes elsewhere.
  Over-budget geometry fails closed. A quarter of the selected slots can go to transients.
  With `cmu.lighting.cinematic_adaptive`, sustained slow frames during combat or in scenes with many
  lights or projected shadows halve the source cap and skip scattering. Recovery takes two stable or quiet seconds. The preset and targets stay put.

## Reproduce the review

Start a local client and server. The server command requires Mapping permissions and a test
session. Use a disposable server. The reference map is a separately loaded, powered copy,
and the review command moves the named player.

```text
cmu_cinematic_demo <player> reference
cmu_cinematic_demo <player> capture 3
cmu_cinematic_demo <player> resume
cmu_cinematic_demo <player> bush
cmu_cinematic_demo <player> materials
cmu_cinematic_demo <player> water
cmu_cinematic_demo <player> industrial-static
```

With High selected, use `cmu_cinematic_debug heights` to check receiver alignment,
`cmu_cinematic_debug received` to isolate only shadows on other sprites and
`cmu_cinematic_debug contacts` for the combined shadow field. Return with
`cmu_cinematic_debug all` before comparing `cmu_cinematic_debug disable received` and
`cmu_cinematic_debug enable received`. That switch affects only the attenuation of
foreground surfaces. Keep both camera and lamps stationary between captures.

In the reference hall use `view 224.5 -138.5` to check a marine under street lights and
`view 105.5 -105.5` for blue tubes. Move from `view 223.9 -145.5` to `view 224.5 -145.5`
in small steps to check the reveal at the wall. The `bush` scene loads the main USSBush
deck in isolation. Use `cmu_cinematic_debug contacts` on High to inspect the ground mask
and `cmu_cinematic_debug snapshot` for one unaltered viewport PNG.

For the road crossing on StableGarrison, run `cmu_cinematic_demo <player> view 199.25 -135.4`.
Compare all three traffic lights in the viewport and in `cmu_cinematic_debug contacts`.
At `view 222 -138.5`, look for the two projections on opposite sides of the marine.
Step across the midpoint and verify the two strengths change without flipping the body.
Use `cmu_cinematic_debug all` to leave the diagnostic view.

In the StableGarrison copy, try the beige carpet at `view 205.65 -150.45`, the blue
road barriers at `view 187.5 -135.4` and the landing pad at `view 86.5 -3.5`.
Compare `cmu_cinematic_debug disable contacts` and `cmu_cinematic_debug all`.
Use `cmu_cinematic_debug quality 0` and `cmu_cinematic_debug quality 3` to compare
the landing lights. These commands affect only the local graphics setting.

To reproduce the vendor transition in `reference`, select Medium, then move through
`view 213.9 -146`, `view 214.5 -146`, `view 215.5 -146`, `view 216.5 -146` and `view 217.5 -146`.
Check the three displays above the car. For muzzle effects run `cmu_cinematic_debug shot`
on a local test client and trigger one shot within ten seconds. This arms one viewport PNG.
Use `cmu_cinematic_debug atmosphere` near the streetlights to inspect the air by itself.

Wait for the player to arrive before starting a capture. The capture pauses the review map
and holds the player still. After the client reports completion, use `resume` to release the
review freeze or switch to another review scene. The material scene has matte metal, polished
metal, sterile tile and wet metal from left to right. The water scene adds shallow water and
a submerged marine. Use `state lamp-off`, `state screens-off`, `state alarm`, `state spotlight`
and `state all` on the industrial set to isolate changes.

For a repeatable timing comparison run `view 199.25 -135.4` followed by `capture 4`.
The counters `atlas_updates` and `projection_builds` in each preset row are totals across
the sampled frames. The first counts repainted cells and the second counts casters whose
light selection ran. Neither counts final shadow draws. `cinematic_cpu_ms` is the mean CPU
time in the effect, while `p50_ms` and `p95_ms` cover the entire frame.

Each row also reports the final frame's eligible sprites (`candidates`), valid silhouettes
(`detailed`), active per-light projections (`casts`), grouped sprites (`batched`) and groups
(`batches`). Use `cmu_cinematic_debug sample` for a six-second live sample without locking
the camera or changing graphics settings. An optional duration accepts 1 to 60 seconds.
Use `cmu_cinematic_debug sample 60` after warm-up. The log includes the median, p95,
p99 and worst frame interval, the camera motion count, lighting CPU time and the peak
bytes held by the lighting render targets. This is independent of the fixed-camera five-preset comparison.

The client writes unmodified world viewport PNGs and `frame-times.log` under
`cinematic-lighting/<UTC>` in its user data directory. Each preset has a two-second warm-up.
Timing finishes before readbacks. Compare frames only at the same zoom, camera, resolution
and power state. Run `cmu_cinematic_stats` for CPU submission time, source count, mesh
rebuilds and render-target memory. Frame intervals include the whole client. Isolated GPU
cost requires a graphics profiler.

Use `cmu_cinematic_debug reflections`, `materials`, `occlusion` or `emissive` on High to
inspect the fields. Return with `cmu_cinematic_debug all`. Check window resize, Off → High
→ Medium → Off, power loss, moving doors, night vision, hidden equipment, lower decks,
weather transitions and dense fire before promoting a preset to a server recommendation.
