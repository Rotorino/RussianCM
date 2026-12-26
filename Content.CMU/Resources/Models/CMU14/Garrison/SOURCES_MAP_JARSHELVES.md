# Laboratory jar shelves

The RMCResearchThingies model uses the jarshelf_9 and jarshelf_0 frames of `_RMC14/Structures/alien_autopsy.rsi`. CC-BY-SA-3.0. Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/7cb618c69b75873f3ce893022fe08d1233b3152d/icons/obj/structures/props/alien_autopsy.dmi

The three rows of recesses retain the repeated stock jar artwork. The cabinet housing, side vents, uprights and lips use solid colors sampled from the corresponding source pixels. Depth is inferred from the roof projection. The model and crops retain the original license.

The stock server component factory ignores saved Sprite overrides. This prototype has no system that publishes a changed state or offset. The saved renderer therefore uses the prototype's full shelf for the six Bosenmori overrides. A live change to the actual client layer selects the matching full or empty pose.

Run Tools/three_d/author_map_jarshelves.py with --check to verify the model and textures.
