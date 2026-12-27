using System.Linq;
using Content.Shared._RMC14.Xenonids.Construction;
using Content.Shared.Doors.Components;
using Content.Shared.Tag;
using Robust.Shared.Map.Components;
using Robust.Shared.Prototypes;

namespace Content.Server.CMU14.Xenomorphs.Packs;

public sealed partial class CMUXenoPackSystem
{
    [Dependency] private TagSystem _tags = default!;
    private static readonly ProtoId<TagPrototype> WallTag = "Wall";

    // CM base walls have the Wall tag and support resin. Windows can have
    // the same collision mask, and an airlock can be closed during a survey.
    public bool IsBuildingWall(EntityUid grid, Vector2i tile)
    {
        foreach (var uid in _map.GetAnchoredEntities(grid, Comp<MapGridComponent>(grid), tile))
        {
            if (TerminatingOrDeleted(uid) || HasComp<DoorComponent>(uid) ||
                HasComp<XenoConstructionMinRangeComponent>(uid)) continue;
            if (_tags.HasTag(uid, WallTag) && HasComp<XenoConstructionSupportComponent>(uid))
                return true;
        }
        return false;
    }

    // A regular bay needs another 2x2 post. Close the shorter, irregular
    // space at a cavern edge with a single cross wall and a usable doorway.
    private static void AnchorToWall(CMUPackTerrainComponent nav,
        HashSet<Vector2i> ready, Dictionary<Vector2i, ResinModule> posts,
        HashSet<Vector2i> solid, TimeSpan now, Func<Vector2i, bool> blocked,
        Func<Vector2i, bool>? buildingWall)
    {
        if (nav.CavernWalls.Count == 0 && buildingWall == null) return;
        var busy = new HashSet<Vector2i>();
        var seams = new HashSet<Vector2i>();
        foreach (var module in nav.Modules)
        {
            if (module.WallSpan == null) continue;
            seams.UnionWith(module.Tiles);
            if (module.AddedAt is {} added && now - added < TimeSpan.FromSeconds(90) &&
                !module.Tiles.All(nav.Built.Contains))
                busy.Add(module.Center);
        }

        bool Clear(Vector2i p) => nav.Ground.Contains(p) && !nav.Lava.Contains(p) &&
            !nav.Planned.Contains(p) && !nav.Built.Contains(p) && !nav.Exclusion.Contains(p);
        var spans = new List<(ResinModule Root, Vector2i Face, Vector2i Dir, int Gap)>();
        foreach (var corner in ready)
        {
            var post = posts[corner];
            if (busy.Contains(post.Center)) continue;
            foreach (var face in post.Tiles)
            foreach (var dir in Steps)
            {
                if (!Clear(face + dir)) continue;
                // Only real rock or an intact building wall can end a span.
                for (var gap = 1; gap <= 6; gap++)
                {
                    var end = face + dir * (gap + 1);
                    if (nav.CavernWalls.Contains(end) ||
                        (!nav.Lava.Contains(end) && !nav.Exclusion.Contains(end) &&
                         !nav.Planned.Contains(end) && !nav.Built.Contains(end) &&
                         (!nav.Ground.Contains(end) || blocked(end)) && buildingWall?.Invoke(end) == true))
                    {
                        spans.Add((post, face, dir, gap));
                        break;
                    }
                    if (!Clear(end)) break;
                }
            }
        }

        foreach (var (root, face, dir, gap) in spans.OrderBy(s => s.Gap))
        {
            if (busy.Contains(root.Center)) continue;
            var cross = new Vector2i(-dir.Y, dir.X);
            var line = Enumerable.Range(1, gap).Select(i => face + dir * i).ToList();
            // Keep adjacent bays open. Avoid layering two parallel strips
            // against the same cliff or pinning a gate against another wall.
            if (line.Any(p => !Clear(p) || blocked(p) ||
                    nav.Planned.Contains(p + cross) || nav.Planned.Contains(p - cross) ||
                    seams.Contains(p + cross * 2) || seams.Contains(p - cross * 2)))
                continue;

            // Keep the door supported even if the building is demolished.
            // A double opening needs real resin on both ends.
            var width = gap >= 3 ? 2 : 1;
            var first = (gap - width) / 2;
            var doors = line.GetRange(first, width);
            if (doors.Any(p => !nav.Ground.Contains(p + cross) || !nav.Ground.Contains(p - cross) ||
                    solid.Contains(p + cross) || solid.Contains(p - cross))) continue;
            var walls = line.Except(doors).ToList();
            var valid = true;
            foreach (var p in walls)
            {
                if (!FitsCompartment(p, nav.Ground, solid) &&
                    Steps.Count(d => nav.Ground.Contains(p + d) && !solid.Contains(p + d)) != 1)
                {
                    valid = false;
                    break;
                }
                solid.Add(p);
            }
            if (!valid)
            {
                solid.ExceptWith(walls);
                continue;
            }

            void Add(string piece, List<Vector2i> tiles) =>
                nav.Modules.Add(new ResinModule(root.Design, piece, root.Center, tiles)
                    { AddedAt = now, WallSpan = (face, face + dir * (gap + 1)) });
            if (walls.Count > 0) Add("Abutment", walls);
            Add("WallGate", doors);
            seams.UnionWith(line);
            nav.Planned.UnionWith(line);
            foreach (var p in line)
            {
                nav.NoResin.Add(p);
                foreach (var d in Steps) nav.NoResin.Add(p + d);
            }
            busy.Add(root.Center);
        }
    }
}
