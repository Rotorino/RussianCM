# Working Joe storage

The four 32 by 48 ground views come from `Content.CMU/Resources/Textures/CMU14/Structures/WorkingJoe/working_joe_storage.rsi`.

CC-BY-SA-3.0
Taken from cmss13 at https://github.com/cmss13-devs/cmss13/pull/12741 (icons/obj/structures/machinery/working_joe_storage.dmi)

The side silhouettes set the depth of the canopy, rails and bag. The front and rear prints share a centerline at pixel 15.5. The rear print is registered one pixel left of a reflection around 16. The side trim is a quarter pixel thick. Internal profiles and hidden surfaces are inferred. The original 0.25 tile vertical sprite offset aligns the art with the floor.

On Charon two empty backing entities (19910 and 19915) share a grid position and facing with occupied storage bays (11572 and 10266). The review renderer uses the occupied shell once per pair. It leaves the source entities intact. A separated empty bay keeps its own model.

The Lasalle spawner uses the replicated bag selection. Offline seeded previews require both original choices. The existing server replaces the occupied bay with the empty bag model after the occupant leaves. The unseeded map retains an unresolved appearance if the bag has no saved choice.

Run `python Tools/three_d/author_joe_storage.py` from the project root to rebuild the four definitions and texture strips.
