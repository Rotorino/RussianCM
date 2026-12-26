# Pocket lighters

The CMU14 lighter models use three existing sheets under
`Resources/Textures/_RMC14/Objects/Tools/Lighters/`.

* `zippo.rsi` and `goldzippo.rsi` use the closed and open shell artwork and both lighter_flame frames.
* `basic.rsi` uses all five base and raised states and the three lighter_flame frames.

The source metadata credits [cmss13 items.dmi](https://github.com/cmss13-devs/cmss13/blob/master/icons/obj/items/items.dmi).
The basic sheet also credits Hyenh#6078 (313846233099927552) for modifications.
All three sheets and these derived assets retain [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

`Tools/three_d/author_map_lighters.py` separates the case, lid, hinge and wheel
into solids with inferred depth. Front paint and flame timing come from the RSI.
A single opaque open shell represents the two coincident open layers of branded
lighters. The live disposable keeps its selected color underneath the flame.
Only an explicit saved selection proves a disposable finish. Seeded previews
use an intact source group and carry the preview seed. Inventory, equipped
and in-hand art remain with the game's sprite systems.
