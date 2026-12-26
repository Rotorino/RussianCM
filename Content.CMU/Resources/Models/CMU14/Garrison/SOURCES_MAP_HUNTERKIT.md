# Hunter Ship equipment

The 25 pinned equipment variants use the original CMSS13 team art from
[icons/obj/items/hunter/pred_gear.dmi](https://github.com/cmss13-devs/cmss13/blob/52be8a8ceeb165c6a0becc77ecc3c9a644b88fd2/icons/obj/items/hunter/pred_gear.dmi)
under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
The local source is Content.CMU/Resources/Textures/CMU14/HunterShip/obj/items/hunter/pred_gear.rsi.
The derivative surfaces and geometry retain that license.

Tools/three_d/author_map_hunterkit.py partitions the original dropped artwork into
raised solids. Thickness and side relief are inferred. The top view retains the
source pixels and the pinned orientation. The placement offset rounds the wrapper
offset to its nearest source pixel. The existing shelf bindings are unchanged.

The herbal pack layers repeat one graphic at every stock stack level.
Full injectors show the opaque thwei_1 layer over the crystal with the original
0.6, 0.1, 0.1 and 0.1 second delays. The ordinary saved scene records its first
frame. The plain crystal is the native pose below capacity. Unrecognized solution
overrides are outside this binding. The three original Falcon drone positions, screwdriver, rag and belt retain their ship models.

The crystal and filled frames use 37 pixels per tile horizontally. The wirecutters use 48 pixels per tile along both axes. These profiles follow the Hunter shelf artwork to keep the saved placements clear of the adjacent walls and glass. The disabled drone uses 64 pixels per tile for clearance under the gallery relief. The original source pixels, pivots and relief heights are preserved.
