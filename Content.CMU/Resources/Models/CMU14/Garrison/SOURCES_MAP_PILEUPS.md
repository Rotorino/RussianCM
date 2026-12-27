# Burned vehicle pileups

RMCCarPileup uses the original car_pileup state. The rear van, cab, cargo bed, foreground sedan and scattered debris use the painted columns for their roof and side profiles. Inferred depths, unpainted faces and the 31 assembled sections retain the original 123 by 82 frame, including the two partially transparent source colors. The source projection is u = 13.5 + 32 X, v = 73 - 32 Y - 16 Z. The offset of 1.5 tiles east and 1 tile north rotates with the whole pile.

At the unrotated sites, the co-located southern scrapwood moves two source pixels west and six south. The floor board moves eight west and six south. The western carton pose two cells east moves eight pixels south. These render offsets are the nearest clear pixel positions found against neighboring part bounds. The gameplay transforms remain unchanged.

_RMC14/Structures/vehicle_pileup.rsi. CC-BY-SA-3.0. Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/789a362bc55d2d6331bc89699bb4f9f792695853/icons/obj/structures/props/vehicles
