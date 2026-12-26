using System.Linq;

namespace Content.Server.CMU14.Xenomorphs.Packs;

public sealed partial class CMUXenoPackSystem
{
    // A node is the lower left of a 2x2 post. A step spans a pair of doors
    // between facing post edges. Offsetting by one breaks long sight lines.
    internal static void LinkCompounds(CMUPackTerrainComponent nav, HashSet<Vector2i> solid)
    {
        var sites = nav.Modules.Where(m => m.Piece == "Post")
            .GroupBy(m => m.Center).ToDictionary(g => g.Key, g => g.Select(m =>
                new Vector2i(m.Tiles.Min(p => p.X), m.Tiles.Min(p => p.Y))).ToHashSet());
        var pairs = (from a in sites.Keys
                     from b in sites.Keys
                     where (a.X < b.X || a.X == b.X && a.Y < b.Y) && (a-b).LengthSquared <= 48*48
                     orderby (a-b).LengthSquared
                     select (a,b)).ToArray();
        var degree = new Dictionary<Vector2i,int>();
        foreach (var (a,b) in pairs)
        {
            if (degree.GetValueOrDefault(a) >= 3 || degree.GetValueOrDefault(b) >= 3) continue;
            var anchors = sites[a];
            var ends = sites[b];
            var queue = new Queue<(Vector2i Pos, int Depth)>();
            var prev = new Dictionary<Vector2i,(Vector2i Pos,Vector2i Gate,Vector2i Dir)>();
            foreach (var p in anchors.OrderBy(p => (p-b).LengthSquared))
                queue.Enqueue((p,0));
            bool Free(Vector2i p) => nav.Ground.Contains(p) && !nav.Planned.Contains(p) &&
                !nav.Exclusion.Contains(p);
            var joined = false;
            while (!joined && queue.TryDequeue(out var node) && prev.Count < 900)
            {
                if (node.Depth >= 8) continue;
                foreach (var dir in Steps)
                {
                    var cross = new Vector2i(-dir.Y,dir.X);
                    for (var n=0; n<3; n++)
                    {
                        var side = n == 0 ? 1 : n == 1 ? -1 : 0;
                        var to = node.Pos + dir*4 + cross*side;
                        if (prev.ContainsKey(to) || anchors.Contains(to)) continue;
                        // Select the shared row or column at the stagger.
                        var gate = GateStart(node.Pos, to, dir);
                        if (!Free(gate) || !Free(gate+dir)) continue;
                        if (!ends.Contains(to))
                        {
                            if (!Free(to) || !Free(to+Steps[0]) || !Free(to+Steps[1]) ||
                                !Free(to+new Vector2i(1,1))) continue;
                            queue.Enqueue((to,node.Depth+1));
                        }
                        prev[to]=(node.Pos,gate,dir);
                        if (!ends.Contains(to)) continue;
                        // Commit the whole span or nothing. A later bend can
                        // intersect an earlier gate, or close a narrow rock gap.
                        var pieces = new List<ResinModule>();
                        var used = new HashSet<Vector2i>();
                        var trial = new HashSet<Vector2i>(solid);
                        var center = new Vector2i((a.X+b.X)/2,(a.Y+b.Y)/2);
                        if (nav.LinkEnds.ContainsKey(center)) continue;
                        var valid = true;
                        var p = to;
                        while (valid && !anchors.Contains(p))
                        {
                            var (before,start,step) = prev[p];
                            valid = used.Add(start) && used.Add(start+step);
                            pieces.Add(new ResinModule("Link","Gate",center,[start,start+step]));
                            p = before;
                            if (anchors.Contains(p)) break;
                            var post = CMUResinKit.Chain("Post",p.X,p.Y,0).ToList();
                            foreach (var tile in post)
                            {
                                if (!used.Add(tile) || !FitsCompartment(tile,nav.Ground,trial))
                                {
                                    valid = false;
                                    break;
                                }
                                trial.Add(tile);
                            }
                            pieces.Add(new ResinModule("Link","Post",center,post));
                        }
                        if (!valid) continue;
                        nav.Modules.AddRange(pieces);
                        nav.Planned.UnionWith(used);
                        solid.UnionWith(trial);
                        foreach (var tile in used)
                        {
                            nav.NoResin.Add(tile);
                            foreach (var d in Steps) nav.NoResin.Add(tile+d);
                        }
                        nav.LinkEnds[center] = (p,to);
                        degree[a] = degree.GetValueOrDefault(a)+1;
                        degree[b] = degree.GetValueOrDefault(b)+1;
                        joined = true;
                        break;
                    }
                    if (joined) break;
                }
            }
        }
    }
}
