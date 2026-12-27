# Portable dialysis console

The dropped model combines portadialysis, unhooked, battery0 and the current charge indicator from the source RSI. The separate housing, chamber, panel, underside runners and loose tube heights are inferred. Every battery state retains 395 painted pixels. No new texture slots are required.

ItemSlotsSystem spawns RMCPowerCell at MapInit with 1000 of 1000 charge. PowerCellSystem raises PowerCellChangedEvent on insertion. IVDripSystem selects Full. GenericVisualizer uses a literal DialysisVisualLayers.Battery string key, distinct from the original enum slot, adding the indicator over battery0. The saved projection expects this initialized battery100 appearance. The client honors the visible state, including battery0 before initialization. Detaching, attached and filtering appearances remain with the original visualizer. The shared IV system detaches the unit when it leaves the hand. Saved cell or active-state overrides are outside this binding.

The two adjacent units on each Barkers desk stack in draw order clear of the defibrillator. Bosenmori has one console supported by the upper pair of glasses and one sharing a desk with the recharger and bone gel. The steel desk uses the center of the table between the raised fasteners. Source coordinates are unchanged. See dialysis-placement-review.json for shifts, emitted neighbors and both mesh exports. CMU3DDialysisTest awaits a connected run.

_RMC14/Objects/Medical/portable_dialysis.rsi. CC-BY-SA-3.0. Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/0525b5ada7da1afcd9b260e76d5fea01500d9c8d/icons/obj/items/medical_tools.dmi
