# Synthetic maintenance station

The cropped panels and model derive from _RMC14/Structures/Machines/synth_charger.rsi, credited to [cmss13](https://github.com/cmss13-devs/cmss13/blob/1574b8777d8b8237a588f99fb23ce5edb2b443fc/icons/obj/structures/machinery/synth_charger.dmi), CC-BY-SA-3.0. Adaptations retain this license.

The housing uses a recessed bay, projecting step, side rails and control console. Depth and concealed panels are inferred. The status poses carry the initial full indicator. Each charge pose holds the empty-station housing and its own unshaded indicator. The live selector combines the actual two layer frames so neither clock controls the other.

Unmodified saved units use ComponentInit before the power network ticks. The receiver starts unpowered, occupancy is empty and internal charge is 15000 of 15000. Explicitly modified stations require live appearance data. The stock visualizer maps five charge levels and never selects statn_c40.
