# Hunter Ship ores and slag

The [CM-SS13 development team’s mining artwork](https://github.com/cmss13-devs/cmss13/blob/52be8a8ceeb165c6a0becc77ecc3c9a644b88fd2/icons/obj/structures/props/mining.dmi)
is in `CMU14/HunterShip/obj/structures/props/mining.rsi`. The art and derivatives use
[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

`Tools/three_d/author_map_ores.py` derives stepped solid profiles from the original
silhouettes and gradients. The side colors and facet heights are inferred.
The south-facing wrappers retain the stock layer and four-decimal sprite offset.
Physical placement aligns these offsets to the source pixel grid, within 0.00006 tiles.
