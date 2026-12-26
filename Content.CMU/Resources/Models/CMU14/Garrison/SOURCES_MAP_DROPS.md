# Dropped light and chemistry props

The original sprites, derivative textures and models retain CC BY-SA 3.0.
The RSI metadata records the individual artists and upstream revisions.

* _RMC14/Objects/Misc/flares.rsi and _RMC14/Objects/Misc/cas_flares.rsi
  use [CMSS13 lighting art](https://github.com/cmss13-devs/cmss13/blob/274dffcf8574897b6b8fbcad07d81aa0f28292bb/icons/obj/items/lighting.dmi)
  and [the later revision](https://github.com/cmss13-devs/cmss13/blob/884db783073c035b756c175b1bc75fb43279803e/icons/obj/items/lighting.dmi).
  The flame artwork credits VictorJob.
* _RuMC14/Objects/Misc/flares.rsi credits hubaruba on Discord.
* Objects/Specific/Chemistry/pills_canister.rsi credits
  [CEV-Eris](https://github.com/discordia-space/CEV-Eris/blob/2b969adc2dfd3e9621bf3597c5cbffeb3ac8c9f0/icons/obj/chemical.dmi).

Tools/three_d/author_map_drops.py keeps the stock top faces and infers curvature
and thickness. The unlit overlay is transparent. The spent overlay is composited
over the original base. The burning models use the original 100 ms frame times,
linear layer tint and alpha, with raised strips of flame above the body. Only
the solid casing participates in support. Light intensity, fading and effects
remain with the game systems.

The Bosenmori saves include two client-only Sprite substitutions. The server
ignores Sprite, so those props start at their ordinary client prototype pivots.
Render-only offsets align five Fort McNeil lights and the two bottle groups in
Shepherd's Pride and Tartarus with the rack shelf. See drops-placement-review.json
for saved values, emitted geometry and the two export checks.
