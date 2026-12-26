using System.Linq;

namespace Content.Server.CMU14.Xenomorphs.Packs;

public sealed partial class CMUXenoPackSystem
{
    // The first cell touches a building, rock face or existing bay. The local
    // X axis runs into the room. Check each segment against the return lane.
    private static readonly string[] SmallBays = ["Dogleg", "Hook", "Elbow", "Bar"];

    private static void FillTightSpaces(CMUPackTerrainComponent nav)
    {
        var compact = nav.PreferredLayout == "Compact";
        var count = 0;
        var budget = Math.Clamp(nav.Ground.Count / 55, 1, 40);
        var occupied = new HashSet<Vector2i>(nav.Planned);
        var margin = new HashSet<Vector2i>();
        // Inspect only real edges, never treat an arbitrary survey radius
        // as a wall. A small freestanding room can start at its marker.
        var seed = nav.Modules.Count == 0;
        foreach (var root in nav.Trail.Concat(nav.Ground).Distinct())
        {
            if (count >= budget) break;
            if (!Free(root) || !Steps.Any(d => nav.CavernWalls.Contains(root + d) ||
                nav.Planned.Contains(root + d)) && !(seed && nav.Trail.Contains(root))) continue;
            if (!compact && !seed && !Steps.Any(d => nav.CavernWalls.Contains(root + d))) continue;

            var placed = false;
            foreach (var name in SmallBays)
            {
                for (var turn = 0; turn < 4 && !placed; turn++)
                {
                    var forward = Steps[turn];
                    if (!(seed && nav.Trail.Contains(root)) && !nav.CavernWalls.Contains(root - forward) &&
                        !nav.Planned.Contains(root - forward)) continue;
                    for (var sign = -1; sign <= 1 && !placed; sign += 2)
                    {
                        var side = Steps[(turn + 1) % 4] * sign;
                        var cells = new List<Vector2i>();
                        var fit = true;
                        foreach (var at in CMUResinKit.Chain(name, 0, 0, 0))
                        {
                            var tile = root + forward * at.X + side * at.Y;
                            if (!Free(tile)) { fit = false; break; }
                            if (!FitsCompartment(tile, nav.Ground, occupied)) { fit = false; break; }
                            occupied.Add(tile);
                            cells.Add(tile);
                        }
                        if (!fit)
                        {
                            occupied.ExceptWith(cells);
                            continue;
                        }
                        nav.Modules.Add(new ResinModule("Compact", name, root, cells));
                        nav.Planned.UnionWith(cells);
                        foreach (var cell in cells)
                        for (var x = -2; x <= 2; x++)
                        for (var y = -2; y <= 2; y++)
                            margin.Add(cell + new Vector2i(x, y));
                        count++;
                        placed = true;
                    }
                }
                if (placed) break;
            }
        }

        bool Free(Vector2i tile) => nav.Ground.Contains(tile) && !occupied.Contains(tile) &&
            !nav.Exclusion.Contains(tile) && !nav.Lava.Contains(tile) && !margin.Contains(tile);
    }
}
