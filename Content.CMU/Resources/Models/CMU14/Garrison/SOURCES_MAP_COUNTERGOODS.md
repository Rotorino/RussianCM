# Loose counter goods

The two source images and their derivative geometry and textures retain CC BY-SA 3.0.

* RMCFoodDonut uses donut1 from _RMC14/Objects/Consumable/Food/donuts.rsi,
  credited to [CMSS13](https://github.com/cmss13-devs/cmss13/blob/134b9b90f2d59c11f05e7e3faf06f0a971482809/icons/obj/items/food.dmi).
* BrokenBottle uses icon from Objects/Misc/broken_bottle.rsi,
  credited to [CEV-Eris](https://github.com/discordia-space/CEV-Eris/raw/f7aa28fd4b4d0386c3393d829681ebca526f1d2d/icons/obj/drinks.dmi).

Tools/three_d/author_map_countergoods.py retains the original top art, including
the dark central recess and the uneven glass edges. Depth and curvature are inferred.
The client creates the dropped doughnut at its prototype pivot. The server ignores
the Bosenmori Sprite offset and the prototype has no appearance component.

Near walls, a console and two coffee cups, the renderer tests nearby pixel positions
before stacking. The six render shifts are confined to the two Fort McNeil props,
two LV624 bottles and one doughnut in each Hybrisa save. No map records change.
See countergoods-placement-review.json for exact coordinates and contact checks.
