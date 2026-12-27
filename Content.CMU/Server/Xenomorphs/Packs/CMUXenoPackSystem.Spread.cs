using System.Linq;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Components;

namespace Content.Server.CMU14.Xenomorphs.Packs;

public sealed partial class CMUXenoPackSystem
{
    // Assign both routes before the construction pass. Retain a working pair
    // across ticks, but never reserve a slot for a casualty or a Queen order.
    internal HashSet<EntityUid> AssignWeedCrew(EntityUid grid, CMUPackTerrainComponent nav,
        IEnumerable<EntityUid> workers, List<Vector2i> threats, TimeSpan now)
    {
        var assigned = new HashSet<EntityUid>();
        var crew = workers.Where(u => Transform(u).GridUid == grid &&
            Comp<MobStateComponent>(u).CurrentState == MobState.Alive &&
            Comp<CMUXenoMarchComponent>(u) is { Builder: true, Frontline: false } &&
            nav.Ground.Contains(PositionOf(u))).ToArray();
        // Keep at least half the available builders on construction.
        var slots = Math.Min(2, crew.Length / 2);
        if (slots == 0) return assigned;
        var drones = crew.Where(u => Comp<CMUXenoMarchComponent>(u).Caste == "Drone")
            .OrderByDescending(u => Comp<CMUXenoMarchComponent>(u).Job == "Seed")
            .Take(slots).ToArray();
        var goals = new List<Vector2i>();
        bool Open(Vector2i p) => !nav.Built.Contains(p) && !nav.Lava.Contains(p) &&
            !nav.Passages.ContainsKey(p) && !nav.Exclusion.Contains(p) && !nav.Planned.Contains(p) &&
            now >= nav.WeedRetry.GetValueOrDefault(p) && threats.All(m => (p-m).LengthSquared >= 100);
        bool Dry(Vector2i p) => _mats.GetWeedsOnFloor(Cell(grid, p)) == null;

        // Reserve both existing destinations first, even if the first Drone
        // just finished and needs to choose a different patch this tick.
        foreach (var uid in drones)
        {
            var march = Comp<CMUXenoMarchComponent>(uid);
            if (march.Job != "Seed" || march.Work is not {} goal) continue;
            var here = PositionOf(uid);
            // Measure remaining path, since a route around a wall may initially
            // take the Drone farther from its destination.
            var distance = march.Route.Count - march.Cursor;
            if (distance < march.BestDistance)
            {
                march.BestDistance = distance;
                march.LastProgress = now;
            }
            if (!Open(goal) || !Dry(goal)) continue;
            if (now - march.LastProgress < TimeSpan.FromSeconds(12))
            {
                if (now >= march.NextRoute)
                {
                    march.Route = BroodRoute(grid, here, goal, null, nav);
                    march.Cursor = 0;
                    march.NextRoute = now + TimeSpan.FromSeconds(4);
                }
                if (march.Route.Count != 0)
                {
                    assigned.Add(uid);
                    goals.Add(goal);
                    continue;
                }
            }
            nav.WeedRetry[goal] = now + TimeSpan.FromSeconds(45);
        }

        if (assigned.Count == drones.Length || now < nav.NextWeedSurvey) return assigned;
        // Sample every room on the connected floor, independent of the
        // construction districts. Avoid a full floor of entity lookups.
        if (nav.WeedPatches.Count == 0)
            foreach (var patch in nav.Ground.GroupBy(p => (p.X >> 2, p.Y >> 2)))
                nav.WeedPatches.Add(patch.ToArray());
        var probe = nav.WeedProbe++;
        var samples = nav.WeedPatches.Select(patch => patch[probe % patch.Length])
            .Where(Open).ToArray();
        foreach (var uid in drones)
        {
            if (assigned.Contains(uid)) continue;
            var march = Comp<CMUXenoMarchComponent>(uid);
            var here = PositionOf(uid);
            // Plant along the way. Prefer a new edge a short run away over
            // walking back to fill holes still growing around the last node.
            float Score(Vector2i p)
            {
                var distance = (here-p).LengthSquared;
                return Math.Abs(distance - 12*12) + (distance < 36 ? 400 : 0);
            }
            foreach (var goal in samples.Where(p => goals.All(g => (g-p).LengthSquared >= 12*12))
                         .OrderBy(Score).Where(Dry).Take(3))
            {
                var path = BroodRoute(grid, here, goal, null, nav);
                if (path.Count == 0)
                {
                    nav.WeedRetry[goal] = now + TimeSpan.FromSeconds(45);
                    continue;
                }
                march.Site = null;
                march.Module = null;
                march.Panel = null;
                march.Exact = false;
                march.Job = "Seed";
                march.Work = goal;
                march.Route = path;
                march.Cursor = 0;
                march.LastProgress = now;
                march.BestDistance = path.Count;
                march.NextRoute = now + TimeSpan.FromSeconds(4);
                goals.Add(goal);
                assigned.Add(uid);
                break;
            }
        }
        // Lend unused workers back to construction until the next sweep.
        if (assigned.Count < drones.Length)
            nav.NextWeedSurvey = now + TimeSpan.FromSeconds(4);
        return assigned;
    }
}
