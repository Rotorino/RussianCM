using System.Linq;
using Robust.Shared.Map.Components;
using Content.Shared._RMC14.Entrenching;
using Content.Shared._RMC14.Xenonids.Construction;

namespace Content.Server.CMU14.Xenomorphs.Packs;

public sealed partial class CMUXenoPackSystem
{
    // Prove that every open neighbour can still reach every other one by
    // cardinal movement. A long return can require going around a full arm.
    public static bool FitsCompartment(Vector2i site, HashSet<Vector2i> ground, HashSet<Vector2i> occupied)
    {
        bool Open(Vector2i p) => p != site && ground.Contains(p) && !occupied.Contains(p);
        var edges = Steps.Select(d => d+site).Where(Open).ToHashSet();
        if (edges.Count < 2) return false;
        var from = edges.First();
        foreach (var (p,_) in ReachAround(from))
        {
            edges.Remove(p);
            if (edges.Count == 0) return true;
        }
        return false;

        IEnumerable<(Vector2i, int)> ReachAround(Vector2i start)
        {
            var seen = new HashSet<Vector2i>{start};
            var q = new Queue<(Vector2i,int)>();
            q.Enqueue((start,0));
            while (q.TryDequeue(out var item))
            {
                yield return item;
                if (item.Item2 >= 30) continue;
                foreach (var d in Steps)
                {
                    var next = item.Item1+d;
                    if (Open(next) && seen.Add(next)) q.Enqueue((next,item.Item2+1));
                }
            }
        }
    }

    public static void PlanCompounds(CMUPackTerrainComponent nav, IEnumerable<Vector2i>? extraSites = null)
    {
        nav.LineCrew.Add(new ResinDistrict(nav.Start));
        nav.LineCrew.Add(new ResinDistrict(nav.Start));
        nav.Exclusion.UnionWith(nav.NoResin);
        var sites = new List<Vector2i>();
        var wide = 0;
        // Rank rooms by usable footprint. Choose open chambers first,
        // then fit overlapping baffles across the narrow connections.
        int Room(Vector2i p) => Reach(nav.Ground,p,11).Count();
        var choices = nav.Trail.Concat(extraSites ?? []).Distinct()
            .Where(p => nav.Ground.Contains(p) && !nav.NoResin.Contains(p))
            .Select(p => (Tile:p, Size:Room(p))).OrderByDescending(s => s.Size).ToList();
        foreach (var (origin,size) in choices)
        {
            if (nav.PreferredLayout == "Compact") break;
            if (sites.Any(p => (origin-p).LengthSquared < 20*20)) continue;
            var k = nav.Trail.IndexOf(nav.Trail.MinBy(p => (origin-p).LengthSquared));
            var approach = k == 0 ? nav.Start : nav.Trail[k-1];
            var dir = approach-origin;
            var turn = Math.Abs(dir.X) > Math.Abs(dir.Y) ? dir.X > 0 ? 3 : 1 : dir.Y > 0 ? 0 : 2;
            var design = nav.PreferredLayout ?? (size >= 208 ? (wide%2==0 ? "Pinwheel":"Bastion") : "Switchback");
            var best = float.MinValue;
            var center = origin;
            var pieces = CMUResinKit.Plans[design].Select(p => (p.Piece,
                Cells:CMUResinKit.Chain(p.Piece,p.X,p.Y,p.Turn).Select(v=>CMUResinKit.Rotate(v,turn)).ToArray())).ToArray();
            bool Free(Vector2i p) => nav.Ground.Contains(p) && !nav.Exclusion.Contains(p) && !nav.Planned.Contains(p);
            foreach (var (at,distance) in Reach(nav.Ground,origin,6))
            {
                if (!Free(at) || sites.Any(p => (at-p).LengthSquared < 20*20)) continue;
                var score = -distance*0.7f;
                foreach (var piece in pieces)
                {
                    var usable = piece.Cells.Count(v => Free(at+v));
                    score += usable + (usable == piece.Cells.Length ? 3 : 0);
                }
                if (score <= best) continue;
                best = score;
                center = at;
            }
            if (best < (design=="Switchback" ? 14 : 52)) continue;
            sites.Add(center);
            if (design!="Switchback") wide++;
            // Clip entire posts at rock, then connect surviving neighbours.
            // A door pair bridges the exact gap between two different posts.
            var posts = new HashSet<Vector2i>();
            foreach (var (piece,offsets) in pieces)
            {
                if (piece == "Gate")
                {
                    var a = center+offsets[0];
                    var b = center+offsets[1];
                    if (Free(a) && Free(b) && posts.Contains(a+(a-b)) && posts.Contains(b+(b-a)))
                    {
                        nav.Modules.Add(new ResinModule(design,piece,center,[a,b]));
                        nav.Planned.Add(a);
                        nav.Planned.Add(b);
                    }
                    continue;
                }
                var accepted = new List<Vector2i>();
                foreach (var offset in offsets)
                {
                    var p = center+offset;
                    if (!Free(p) || !FitsCompartment(p,nav.Ground,nav.Planned)) continue;
                    nav.Planned.Add(p);
                    accepted.Add(p);
                }
                if (accepted.Count == offsets.Length)
                {
                    nav.Modules.Add(new ResinModule(design,piece,center,accepted));
                    posts.UnionWith(accepted);
                }
                else nav.Planned.ExceptWith(accepted);
            }
        }
        // A clipped post without any viable link is clutter, not a compartment.
        var supports = new HashSet<Vector2i>();
        foreach (var m in nav.Modules.Where(m => m.Piece == "Gate"))
        {
            var d = m.Tiles[1]-m.Tiles[0];
            supports.Add(m.Tiles[0]-d);
            supports.Add(m.Tiles[1]+d);
        }
        nav.Modules.RemoveAll(m => m.Piece == "Post" && !m.Tiles.Any(supports.Contains));
        nav.Planned.Clear();
        foreach (var m in nav.Modules)
            nav.Planned.UnionWith(m.Tiles);
        FillTightSpaces(nav);
        LinkCompounds(nav, nav.Modules.Where(m => !m.IsDoor).SelectMany(m => m.Tiles).ToHashSet());
        // Keep ordinary screen builders from filling the escape slots.
        foreach (var p in nav.Planned)
        {
            nav.NoResin.Add(p);
            foreach (var d in Steps) nav.NoResin.Add(p+d);
        }
    }

    // Survey markers are navigational hints. The hive can close every bay
    // with doors, keeping its own access through the solid posts.
    public static bool FitsPanel(CMUPackTerrainComponent nav, Vector2i p, bool door)
    {
        if (!nav.Planned.Contains(p) || !nav.Ground.Contains(p))
            return false;
        if (door) return true;
        // A post built against rock can leave its last corner accessible
        // from just one tile. Filling that dead end cannot split a route.
        var exits = Steps.Count(d => nav.Ground.Contains(p+d) && !nav.SolidResin.Contains(p+d));
        return exits == 1 || FitsCompartment(p, nav.Ground, nav.SolidResin);
    }

    internal void ObserveConstruction(EntityUid grid, CMUPackTerrainComponent nav)
    {
        if (nav.Breakthroughs.Count > 0)
            ReclaimBreach(grid, nav);
        nav.Built.Clear();
        nav.SolidResin.Clear();
        nav.Gates.Clear();
        var walls = EntityQueryEnumerator<XenoConstructionMinRangeComponent,TransformComponent>();
        while (walls.MoveNext(out var id,out _,out var xf))
        {
            if (xf.GridUid != grid) continue;
            var proto = MetaData(id).EntityPrototype?.ID;
            if (proto is "DoorXenoResin" or "DoorXenoResinThick")
                nav.Gates[PositionOf(id)] = id;
            else if (proto is not ("WallXenoResin" or "WallXenoResinThick"))
                continue;
            else
                nav.SolidResin.Add(PositionOf(id));
            nav.Built.Add(PositionOf(id));
        }
    }

    // When the pack has opened a lane, preserve that lane and turn the
    // flanking barricades into work orders. A worker still needs safe
    // access, plasma, weeds and a legal construction tile for each panel.
    private void ReclaimBreach(EntityUid grid, CMUPackTerrainComponent nav)
    {
        var now = _clock.CurTime;
        foreach (var (gap, breach) in nav.Breakthroughs.ToArray())
        {
            if (now < breach.Review || !TerminatingOrDeleted(breach.Barricade)) continue;
            nav.Breakthroughs.Remove(gap);
            if (!nav.Ground.Contains(gap) || nav.Exclusion.Contains(gap)) continue;
            var map = Comp<MapGridComponent>(grid);
            if (AnchoredAt<BarricadeComponent>(grid, map, gap)) continue;
            var occupied = new HashSet<Vector2i>(nav.Planned);
            occupied.UnionWith(nav.SolidResin);
            foreach (var side in Steps)
            {
                var cells = new List<Vector2i>();
                for (var d = 1; d <= 3; d++)
                {
                    var tile = gap + side * d;
                    if (!nav.Ground.Contains(tile) || nav.Exclusion.Contains(tile) || nav.Lava.Contains(tile) ||
                        occupied.Contains(tile) || !AnchoredAt<BarricadeComponent>(grid, map, tile) ||
                        !FitsCompartment(tile, nav.Ground, occupied)) break;
                    occupied.Add(tile);
                    cells.Add(tile);
                }
                if (cells.Count == 0) continue;
                var piece = cells.Count switch { 1 => "Stub", 2 => "Bar", _ => "Shield" };
                nav.Modules.Add(new ResinModule("Reclaim", piece, gap, cells) { AddedAt = now });
                nav.Planned.UnionWith(cells);
            }
        }
    }

    private static readonly Vector2i[] BuildOffsets =
        [new(1,0), new(0,1), new(-1,0), new(0,-1), new(1,1), new(-1,1), new(1,-1), new(-1,-1)];

    internal bool AssignModule(EntityUid uid, EntityUid grid, CMUPackTerrainComponent nav,
        CMUXenoMarchComponent march, ResinDistrict district, List<Vector2i> marines, Vector2i front,
        HashSet<ResinModule> claimed, TimeSpan now, bool areaOrder = false)
    {
        if (march.Module == null && now < march.ReviewModule) return false;
        var here = PositionOf(uid);
        var forward = march.Frontline;
        var old = march.Module;
        var trailIndex = nav.Trail.IndexOf(front);
        bool Eligible(ResinModule m)
        {
            if (claimed.Contains(m) || m.Tiles.All(nav.Built.Contains)) return false;
            if (m.WallSpan is {} span)
            {
                if (!nav.SolidResin.Contains(span.Post) ||
                    !nav.CavernWalls.Contains(span.Wall) && !IsBuildingWall(grid, span.Wall)) return false;
                if (m.IsDoor && !m.Tiles.All(p => Steps.Any(d => nav.SolidResin.Contains(p + d))))
                    return false;
            }
            else if (m.Piece == "Gate")
            {
                var d = m.Tiles[1]-m.Tiles[0];
                if (!nav.SolidResin.Contains(m.Tiles[0]-d) || !nav.SolidResin.Contains(m.Tiles[1]+d))
                    return false;
            }
            var center = m.AddedAt == null ? m.Center : m.Tiles[0];
            if (!forward) return areaOrder ||
                                 (center-district.Center).LengthSquared < 65*65;
            var index = nav.Trail.IndexOf(nav.Trail.MinBy(p => (center-p).LengthSquared));
            return (center-front).LengthSquared <= 46*46 && index >= trailIndex-1;
        }
        bool Missing(Vector2i p) => !nav.Built.Contains(p) && now >= nav.Retry.GetValueOrDefault(p) &&
            marines.All(q => (p-q).LengthSquared >= (forward ? 49 : 100));
        if (march.Panel is {} target && !nav.Built.Contains(target) && old != null &&
            Eligible(old) && Missing(target))
        {
            var distance = (here-target).LengthSquared;
            if (distance < march.BestDistance)
            {
                march.LastProgress = now;
                march.BestDistance = distance;
            }
            if (now - march.LastProgress < TimeSpan.FromSeconds(10))
            {
                claimed.Add(old);
                if (now >= march.NextRoute)
                {
                    march.NextRoute = now + TimeSpan.FromSeconds(3);
                    march.Route = BroodRoute(grid, here, march.Work!.Value, null, nav);
                    march.Cursor = 0;
                }
                return true;
            }
            nav.Retry[target] = now + TimeSpan.FromSeconds(30);
        }
        float Cost(ResinModule m)
        {
            if (m == old) return -10000;
            var center = m.AddedAt == null ? m.Center : m.Tiles[0];
            var score = (here-center).LengthSquared;
            // An area has multiple work faces. Let builders finish their
            // current bay, then tend gaps other crews aren't already working.
            if (areaOrder)
                score += 1200 * claimed.Count(other => (other.Center-center).LengthSquared < 14*14);
            else
                score += forward ? (front-center).LengthSquared*3 : (district.Center-center).LengthSquared;
            // Extend the same cell outward, prioritising its supported
            // door pair and replacing a missing leaf before starting a new bay.
            var connected = m.Tiles.Count(p => Steps.Any(d => nav.Built.Contains(p+d*3) || nav.Built.Contains(p+d)));
            // Start from a shared anchor on each side and meet in the gap.
            if (m.Design == "Reclaim")
                score -= 900;
            else if (m.JoinsSites)
                score -= 850;
            else if (m.WallSpan != null)
                score -= 490;
            else if (m.AddedAt != null)
                score -= 160;
            else if (m.Design == "Link")
                score -= connected > 0 ? 950 : 240;
            else if (m.Piece == "Post" && nav.LinkEnds.Values.Any(link =>
                m.Tiles.Contains(link.Start) || m.Tiles.Contains(link.End)))
                score -= 720;
            return score + (here-m.Tiles[0]).LengthSquared/3 - connected*75 -
                m.Tiles.Count(nav.Built.Contains)*180 - (m.IsDoor ? 640 : 0);
        }
        foreach (var m in nav.Modules.Where(Eligible).OrderBy(Cost))
        {
            foreach (var p in m.Tiles.Where(Missing).OrderBy(p =>
                (p-here).LengthSquared - 100*Steps.Count(d => nav.Built.Contains(p+d))))
            {
                if (!FitsPanel(nav,p,m.IsDoor) || _turf.IsTileBlocked(grid,p,Solid,minIntersectionArea:.001f) &&
                    !AnchoredAt<BarricadeComponent>(grid, Comp<MapGridComponent>(grid), p))
                {
                    nav.Retry[p] = now + TimeSpan.FromSeconds(25);
                    continue;
                }
                // A Drone cannot seed its own future wall. Approach an unweeded
                // panel from a free shoulder, including the diagonal of a post.
                var seed = _mats.GetWeedsOnFloor(Cell(grid,p)) == null;
                var stance = BuildOffsets.Select(d => p+d)
                    .Where(q => nav.Ground.Contains(q) && !nav.Built.Contains(q) &&
                        (!seed || !nav.Planned.Contains(q)) &&
                        !_turf.IsTileBlocked(grid,q,Solid,minIntersectionArea:.001f))
                    .OrderBy(q => (q-here).LengthSquared + (nav.Planned.Contains(q) ? 18 : 0) +
                        (seed && _mats.GetWeedsOnFloor(Cell(grid,q)) != null ? 24 : 0))
                    .Select(q => (Vector2i?)q).FirstOrDefault();
                if (stance == null) continue;
                var path = BroodRoute(grid, here, stance.Value, null, nav);
                if (path.Count == 0)
                {
                    nav.Retry[p] = now + TimeSpan.FromSeconds(15);
                    continue;
                }
                march.Site = null;
                march.Exact = false;
                march.Module = m;
                march.Job = (forward ? "Front " : "") +
                    (m.Design == "Reclaim" ? "Reclaim" : m.WallSpan != null ? "Anchor" : m.JoinsSites ? "Join" : m.AddedAt != null ? "Expand" : m.Design);
                march.Panel = p;
                march.Work = stance;
                march.Route = path;
                march.Cursor = 0;
                march.BestDistance = int.MaxValue;
                march.LastProgress = now;
                march.NextRoute = now + TimeSpan.FromSeconds(3);
                claimed.Add(m);
                return true;
            }
        }
        march.ReviewModule = now+TimeSpan.FromSeconds(5);
        return false;
    }

    internal void MonitorWorker(EntityUid grid, CMUPackTerrainComponent nav, EntityUid uid,
        CMUXenoMarchComponent march, Vector2i here, List<Vector2i> marines, TimeSpan now)
    {
        if (march.AnchorSince == default || (here-march.AnchorTile).LengthSquared >= 4 ||
            HasComp<Content.Shared.DoAfter.ActiveDoAfterComponent>(uid))
        {
            march.AnchorSince = now;
            march.AnchorTile = here;
        }
        if (now < march.DetourUntil || now-march.AnchorSince < TimeSpan.FromSeconds(8) ||
            marines.Any(m => (here-m).LengthSquared <= 36)) return;
        march.AnchorSince = now;
        var origin = here;
        var wounded = TryComp<Content.Server.CMU14.Xenomorphs.Runner.CMUCasteCoordinationComponent>(uid,out var a)
            && a.Withdrawing;
        if (wounded && _mats.GetWeedsOnFloor(Cell(grid,origin)) != null) return;
        var next = march.Route.Count > march.Cursor+1 ? march.Route[march.Cursor+1] : here;
        var pick = new List<Vector2i>();
        var best = float.MinValue;
        // Try every first step, even when native steering keeps choosing
        // the same corner. Prefer a junction and avoid the failed direction.
        for (var i=0;i<4;i++)
        {
            var start = here+Steps[(i+march.Recoveries)%4];
            bool Open(Vector2i p) => nav.Ground.Contains(p) && !nav.Built.Contains(p) &&
                !_turf.IsTileBlocked(grid,p,Solid,minIntersectionArea:.001f);
            if (!Open(start)) continue;
            var queue = new Queue<List<Vector2i>>();
            var seen = new HashSet<Vector2i>{here,start};
            queue.Enqueue(new List<Vector2i>{start});
            while (queue.TryDequeue(out var path))
            {
                var p = path[^1];
                if (marines.Any(m => (m-p).LengthSquared < 49)) continue;
                var score = (p-origin).LengthSquared + 4*Steps.Count(d => nav.Ground.Contains(p+d)) -
                    (start == next ? 24 : 0) - (nav.Planned.Contains(p) ? 5 : 0);
                if (wounded && _mats.GetWeedsOnFloor(Cell(grid,p)) != null) score += 50;
                if (score > best) { best = score; pick = path; }
                if (path.Count >= 5) continue;
                foreach (var d in Steps)
                    if (seen.Add(p+d) && Open(p+d)) queue.Enqueue(new List<Vector2i>(path){p+d});
            }
        }
        if (pick.Count == 0) return;
        march.Detour = pick;
        march.DetourUntil = now + TimeSpan.FromSeconds(3);
        march.Recoveries++;
        march.NextRoute = march.DetourUntil;
    }
}
