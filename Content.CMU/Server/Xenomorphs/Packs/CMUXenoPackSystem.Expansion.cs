using System.Linq;

namespace Content.Server.CMU14.Xenomorphs.Packs;

public sealed partial class CMUXenoPackSystem
{
    private sealed record ResinBranch(ResinModule Root, List<Vector2i> Post,
        List<(Vector2i First, Vector2i Second)> Doors, bool Join, float Score);

    // Grow one supported section at a time. A real post and a working pair
    // of doors must exist before the next generation can grow from it.
    public static void ExpandCompounds(CMUPackTerrainComponent nav, TimeSpan now,
        Vector2i front, Func<Vector2i, bool> blocked, Func<Vector2i, bool>? buildingWall = null)
    {
        if (nav.Gates.Count < 2) return;
        var posts = new Dictionary<Vector2i, ResinModule>();
        var corners = new Dictionary<Vector2i, Vector2i>();
        var solid = new HashSet<Vector2i>(nav.SolidResin);
        var busy = new HashSet<Vector2i>();
        foreach (var m in nav.Modules)
        {
            // Let a blocked job be retried without freezing every other edge.
            if (m.WallSpan != null)
            {
                if (!m.IsDoor) solid.UnionWith(m.Tiles);
                continue;
            }
            if (m.AddedAt is {} added && now - added < TimeSpan.FromSeconds(90) &&
                !m.Tiles.All(nav.Built.Contains))
                busy.Add(m.Center);
            if (m.Piece != "Post") continue;
            solid.UnionWith(m.Tiles);
            if (!m.Tiles.All(nav.SolidResin.Contains)) continue;
            var corner = new Vector2i(m.Tiles.Min(p => p.X), m.Tiles.Min(p => p.Y));
            posts[corner] = m;
            foreach (var p in m.Tiles) corners[p] = corner;
        }

        var ready = new HashSet<Vector2i>();
        foreach (var m in nav.Modules)
        {
            if (m.Piece != "Gate" || !m.Tiles.All(nav.Gates.ContainsKey)) continue;
            var delta = m.Tiles[1] - m.Tiles[0];
            if (!corners.TryGetValue(m.Tiles[0] - delta, out var a) ||
                !corners.TryGetValue(m.Tiles[1] + delta, out var b)) continue;
            ready.Add(a);
            ready.Add(b);
        }

        bool Free(Vector2i p) => nav.Ground.Contains(p) && !nav.Exclusion.Contains(p) &&
            !nav.Planned.Contains(p) && !nav.Built.Contains(p) && !nav.Lava.Contains(p);
        var choices = new List<ResinBranch>();
        var visited = new HashSet<Vector2i>();
        foreach (var origin in ready)
        {
            if (busy.Contains(posts[origin].Center)) continue;
            foreach (var dir in Steps)
            {
                var cross = new Vector2i(-dir.Y, dir.X);
                for (var skew = -1; skew <= 1; skew++)
                {
                    var to = origin + dir * 4 + cross * skew;
                    if (ready.Contains(to))
                    {
                        // Finish an open seam, even across two different designs.
                        var gate = GateStart(origin, to, dir);
                        if (!Free(gate) || !Free(gate + dir)) continue;
                        var join = posts[origin].Center != posts[to].Center;
                        choices.Add(new(posts[origin], [], [(gate, gate + dir)], join, join ? 5000 : 3000));
                        continue;
                    }
                    var firstGate = GateStart(origin, to, dir);
                    if (!Free(to) || !Free(firstGate) || !Free(firstGate + dir) || !visited.Add(to)) continue;
                    var post = CMUResinKit.Chain("Post", to.X, to.Y, 0).ToList();
                    if (post.Any(p => !Free(p) || Steps.Any(d =>
                        nav.Planned.Contains(p + d) || nav.Built.Contains(p + d)))) continue;

                    // Close as many sides as possible. Preserve the pinwheel
                    // stagger where terrain permits, then bend around rock.
                    var doors = new List<(Vector2i, Vector2i)>();
                    var connects = false;
                    var score = 0f;
                    foreach (var side in Steps)
                    {
                        var tangent = new Vector2i(-side.Y, side.X);
                        for (var k = 0; k < 3; k++)
                        {
                            var offset = k == 0 ? 1 : k == 1 ? -1 : 0;
                            var anchor = to + side * 4 + tangent * offset;
                            if (!ready.Contains(anchor)) continue;
                            var gate = GateStart(to, anchor, side);
                            if (!Free(gate) || !Free(gate + side)) continue;
                            doors.Add((gate, gate + side));
                            connects |= posts[anchor].Center != posts[origin].Center;
                            score += 300 + (offset == 0 ? 0 : 30);
                            break;
                        }
                    }
                    if (doors.Count == 0) continue;
                    var heading = posts[origin].Design == "Bastion" ? -1 : 1;
                    if (skew == heading) score += 60;
                    if (connects) score += 2000;
                    // Extend toward other sites and the contested approach.
                    var proximity = 0f;
                    foreach (var p in ready)
                    {
                        if (posts[p].Center == posts[origin].Center) continue;
                        proximity = Math.Max(proximity, 196 - (to - p).LengthSquared);
                    }
                    score += proximity + Math.Max(0, 120 - (to - front).LengthSquared / 4);
                    choices.Add(new(posts[origin], post, doors, connects, score));
                }
            }
        }

        foreach (var branch in choices.OrderByDescending(b => b.Score))
        {
            var root = branch.Root;
            if (busy.Contains(root.Center)) continue;
            var tiles = new List<Vector2i>(branch.Post);
            foreach (var (first, second) in branch.Doors)
            {
                tiles.Add(first);
                tiles.Add(second);
            }
            if (tiles.Any(p => !Free(p) || blocked(p)) ||
                branch.Post.Any(p => Steps.Any(d => nav.Planned.Contains(p + d)))) continue;
            var valid = true;
            foreach (var p in branch.Post)
            {
                if (!FitsCompartment(p, nav.Ground, solid))
                {
                    valid = false;
                    break;
                }
                solid.Add(p);
            }
            if (!valid)
            {
                solid.ExceptWith(branch.Post);
                continue;
            }
            void Add(string piece, List<Vector2i> cells) =>
                nav.Modules.Add(new ResinModule(root.Design, piece, root.Center, cells)
                    { AddedAt = now, JoinsSites = branch.Join });
            if (branch.Post.Count > 0) Add("Post", branch.Post);
            foreach (var (first, second) in branch.Doors) Add("Gate", [first, second]);
            foreach (var tile in tiles)
            {
                nav.Planned.Add(tile);
                nav.NoResin.Add(tile);
                foreach (var d in Steps) nav.NoResin.Add(tile + d);
            }
            busy.Add(root.Center);
        }

        AnchorToWall(nav, ready, posts, solid, now, blocked, buildingWall);
    }

    private static Vector2i GateStart(Vector2i from, Vector2i to, Vector2i dir) => new(
        dir.X == 0 ? Math.Max(from.X, to.X) : from.X + (dir.X > 0 ? 2 : -1),
        dir.Y == 0 ? Math.Max(from.Y, to.Y) : from.Y + (dir.Y > 0 ? 2 : -1));
}
