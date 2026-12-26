using System.Linq;
using Content.Server.CMU14.Xenomorphs.Runner;
using Content.Shared.CMU14.CharonsCrucible;
using Content.Shared.CMU14.Expeditions;
using Content.Shared.Doors.Components;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Components;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Hive;
using Content.Shared._RMC14.Xenonids.Weeds;
using Robust.Shared.Map.Components;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Packs;

public sealed partial class CMUXenoPackSystem
{
    private bool PackFloor(EntityUid grid, MapGridComponent comp, Vector2i p)
    {
        if (_map.GetTileRef(grid, comp, p).Tile.IsEmpty ||
            _turf.IsTileBlocked(grid, p, Solid, minIntersectionArea: .001f) ||
            TryComp<CMUPackTerrainComponent>(grid, out var cave) && cave.Lava.Contains(p))
            return false;
        foreach (var anchored in _map.GetAnchoredEntities(grid, comp, p))
            if (HasComp<CMULavaComponent>(anchored) || HasComp<DoorComponent>(anchored)) return false;
        return true;
    }

    public int DeployPack(EntityUid grid, Vector2i center, string caste, int count,
        ref AdminXenoPack? pack, int existing = 0)
    {
        if (!PackCastes.Contains(caste) || count is < 1 or > 30 || existing < 0 || existing + count > 30 ||
            !TryComp<MapGridComponent>(grid, out var comp) || !PackFloor(grid, comp, center) ||
            pack != null && (pack.Grid != grid || !HasComp<HiveComponent>(pack.Hive))) return 0;
        var mix = caste switch
        {
            "Mixed" => MixedPack, "Tier 1" => YoungPack, "Builders" => BuilderPack, _ => new[] { caste },
        };
        var used = new HashSet<Vector2i>();
        foreach (var mob in _lookup.GetEntitiesInRange<MobStateComponent>(_transform.ToMapCoordinates(Cell(grid, center)), 9))
            if (Transform(mob.Owner).GridUid == grid) used.Add(PositionOf(mob.Owner));
        var queue = new Queue<Vector2i>();
        var seen = new HashSet<Vector2i> { center };
        queue.Enqueue(center);
        var placed = 0;
        while (placed < count && queue.TryDequeue(out var p))
        {
            foreach (var d in Steps)
            {
                var q = p + d;
                if ((q - center).LengthSquared <= 49 && seen.Add(q) && PackFloor(grid, comp, q))
                    queue.Enqueue(q);
            }
            if (used.Contains(p)) continue;
            if (pack == null)
            {
                var hive = _distress.TheHive;
                if (!HasComp<HiveComponent>(hive))
                {
                    if (!HasComp<HiveComponent>(_eventHive))
                        _eventHive = _packHives.CreateHive("Event hive", "CMXenoHive");
                    hive = _eventHive;
                }
                pack = new AdminXenoPack(++_nextPack, grid, hive);
            }
            var kind = mix[(existing + placed) % mix.Length];
            var uid = SpawnAtPosition($"CMUXeno{kind}NPC", Cell(grid, p));
            _hives.SetHive(uid, pack.Hive);
            EnsureComp<CMUCasteCoordinationComponent>(uid);
            var march = EnsureComp<CMUXenoMarchComponent>(uid);
            march.Caste = kind;
            march.Builder = kind is "Drone" or "Hivelord";
            march.Wing = !march.Builder && (existing + placed) % 2 == 1;
            march.Job = pack.Order.ToString();
            var admin = EnsureComp<CMUAdminXenoComponent>(uid);
            admin.Pack = pack;
            admin.Wing = (existing + placed) / 3;
            placed++;
        }
        return placed;
    }

    // This survey is local to one admin order. Never attach a descent network
    // to an ordinary round grid, which would change other AI and round rules.
    private CMUPackTerrainComponent? SurveyPack(AdminXenoPack pack, Vector2i goal, string layout, int radius, bool build)
    {
        if (!CMUXenoPanelMessage.Radii.Contains(radius) || !CMUXenoPanelMessage.Layouts.Contains(layout))
            return null;
        var grid = pack.Grid;
        var comp = Comp<MapGridComponent>(grid);
        var site = new CMUPackTerrainComponent
        {
            Start = goal + new Vector2i(0, 1),
            PreferredLayout = layout == "Auto" ? null : layout,
        };
        site.Trail.Add(goal);
        if (TryComp<CMUPackTerrainComponent>(grid, out var cave))
        {
            site.NoResin.UnionWith(cave.Exclusion);
            site.CavernWalls.UnionWith(cave.CavernWalls);
        }
        var todo = new Queue<Vector2i>();
        var seen = new HashSet<Vector2i> { goal };
        todo.Enqueue(goal);
        while (todo.TryDequeue(out var p))
        {
            if (!PackFloor(grid, comp, p))
            {
                if (_map.GetTileRef(grid, comp, p).Tile.IsEmpty || cave?.Lava.Contains(p) == true ||
                    AnchoredAt<CMULavaComponent>(grid, comp, p) ||
                    !FindPassage(grid, comp, p, site))
                {
                    if (IsBuildingWall(grid, p)) site.CavernWalls.Add(p);
                    continue;
                }
            }
            site.Ground.Add(p);
            foreach (var dir in Steps)
            {
                var q = p + dir;
                if ((q - goal).LengthSquared <= radius * radius && seen.Add(q)) todo.Enqueue(q);
            }
        }
        if (site.Ground.Count == 0) return null;
        site.Exclusion.UnionWith(site.NoResin);
        if (!build) return site;
        // Spread work across the connected floor. A large room should not
        // consume all the workers while outlying buildings remain empty.
        foreach (var tile in site.Ground.Reverse())
        {
            if (site.Trail.Count >= 24) break;
            if (site.NoResin.Contains(tile) || site.Trail.Any(t => (t-tile).LengthSquared < 24*24)) continue;
            site.Trail.Add(tile);
        }
        PlanCompounds(site);
        return site.Modules.Count > 0 ? site : null;
    }

    public bool OrderPack(AdminXenoPack pack, List<EntityUid> members, CMUXenoOrder order,
        Vector2i goal, string layout, int radius = 14, bool buildZone = true, bool patrol = false)
    {
        var previous = pack.Construction;
        if (order == CMUXenoOrder.SetZone)
        {
            var survey = SurveyPack(pack, goal, layout, radius, buildZone);
            if (survey == null) return false;
            pack.Zone = new AdminXenoZone(goal, radius, layout, survey, buildZone) { Patrol = patrol };
            // Patrol points are independent of the resin footprint. Pick
            // traversable floor near room entrances and the zone perimeter.
            foreach (var tile in survey.Ground.Reverse())
            {
                if (pack.Zone.Posts.Count >= 32) break;
                if (survey.Planned.Contains(tile) || survey.Exclusion.Contains(tile) ||
                    Steps.Count(d => survey.Ground.Contains(tile + d)) < 3 ||
                    pack.Zone.Posts.Any(x => (tile-x).LengthSquared < Math.Max(25, radius*radius/6))) continue;
                pack.Zone.Posts.Add(tile);
            }
            pack.Zone.Posts.Add(goal);
            ObserveZone(pack, pack.Zone);
            order = CMUXenoOrder.Release;
        }
        else if (order == CMUXenoOrder.ClearZone)
        {
            if (pack.Zone == null) return false;
            pack.Zone = null;
            if (pack.Order == CMUXenoOrder.Fortify) return true;
            order = pack.Order == CMUXenoOrder.FallBack ? CMUXenoOrder.Release : pack.Order;
            goal = pack.Goal;
        }
        else if (order == CMUXenoOrder.FallBack)
        {
            if (pack.Zone == null) return false;
            goal = pack.Zone.Center;
        }
        var site = order == CMUXenoOrder.Fortify ? SurveyPack(pack, goal, layout, Math.Max(22, radius), true) : null;
        if (order == CMUXenoOrder.Fortify && site == null) return false;
        // Ordinary grids do not carry the cavern route graph. Survey the
        // objective separately so an assault can leave its fallback zone.
        CMUPackTerrainComponent? assault = null;
        if (order == CMUXenoOrder.Assault && !HasComp<CMUPackTerrainComponent>(pack.Grid) &&
            (pack.Zone == null || !pack.Zone.Survey.Ground.Contains(goal) || pack.Zone.Radius < radius))
        {
            assault = SurveyPack(pack, goal, "Auto", radius, false);
            if (assault == null) return false;
        }
        pack.AssaultTerrain = assault;
        pack.Goal = goal;
        pack.Order = order;
        pack.Site = site;
        pack.NextSurvey = default;
        foreach (var uid in members)
        {
            if (HasComp<ActorComponent>(uid) || !TryComp<CMUAdminXenoComponent>(uid, out var member) ||
                member.Pack != pack) continue;
            member.Arrived = false;
            member.PatrolGoal = null;
            member.NextPatrol = default;
            var march = Comp<CMUXenoMarchComponent>(uid);
            if (march.Builder && previous != null && previous == pack.Construction) continue;
            march.RallyPost = null;
            march.AnchorSince = default;
            Comp<CMUCasteCoordinationComponent>(uid).PanelPlan = null;
            march.Panel = march.Work = null;
            march.Site = null;
            march.Module = null;
            march.Route.Clear();
            march.Detour.Clear();
            // An assigned cave worker keeps its home district when released.
            if (!TryComp<CMUPackTerrainComponent>(pack.Grid, out var floor) || floor.Districts.Count == 0)
                march.District = 0;
            march.Cursor = 0;
            march.NextRoute = march.ReviewModule = march.Check = default;
            march.Job = order.ToString();
            if (Comp<CMURunnerCombatComponent>(uid).Target == null)
                _packSteering.Unregister(uid);
        }
        return true;
    }

    private void ObserveZone(AdminXenoPack pack, AdminXenoZone zone)
    {
        zone.Sources.Clear();
        var center = _transform.ToMapCoordinates(Cell(pack.Grid, zone.Center));
        foreach (var weed in _lookup.GetEntitiesInRange<XenoWeedsComponent>(center, zone.Radius + 1))
        {
            if (!weed.Comp.IsSource || Transform(weed.Owner).GridUid != pack.Grid ||
                !zone.Survey.Ground.Contains(PositionOf(weed.Owner)) ||
                _mats.GetWeedsOnFloor(_transform.GetMoverCoordinates(weed.Owner), true) != weed.Owner ||
                !_hives.IsMember(weed.Owner, pack.Hive)) continue;
            zone.Sources.Add(weed.Owner);
        }
    }

    // Use different shoulders of a contact, including when multiple wings
    // arrive from the same direction. A blocked flank falls back to the
    // normal route. Never turn a waypoint into the assault destination.
    private static Vector2i ApproachPost(CMUPackTerrainComponent terrain, Vector2i here,
        Vector2i end, int wing, HashSet<Vector2i> danger)
    {
        var delta = here - end;
        if (delta.LengthSquared < 81) return end;
        var axis = Math.Abs(delta.X) >= Math.Abs(delta.Y)
            ? new Vector2i(Math.Sign(delta.X), 0) : new Vector2i(0, Math.Sign(delta.Y));
        var side = new Vector2i(-axis.Y, axis.X);
        var offset = (wing % 3) switch { 1 => 5, 2 => -5, _ => 0 };
        var aim = end + axis * 5 + side * offset;
        var bestScore = int.MaxValue;
        var best = end;
        for (var x = -3; x <= 3; x++)
        for (var y = -3; y <= 3; y++)
        {
            var p = aim + new Vector2i(x, y);
            if (!terrain.Ground.Contains(p) || terrain.Built.Contains(p) ||
                danger.Contains(p) || (p-end).LengthSquared > 81) continue;
            var exits = Steps.Count(d => terrain.Ground.Contains(p+d) && !terrain.Built.Contains(p+d));
            if (exits < 2) continue;
            var score = x*x + y*y + (exits == 4 ? 3 : 0);
            if (score >= bestScore) continue;
            bestScore = score;
            best = p;
        }
        return best;
    }

    private void UpdateAdminPacks(TimeSpan now)
    {
        if (now < _nextPackTick) return;
        _nextPackTick = now + TimeSpan.FromSeconds(1);
        foreach (var group in ActivePacks())
        {
            var pack = group.Key;
            if (pack.Zone is {} zone) ObserveZone(pack, zone);
            if (pack.Order == CMUXenoOrder.Release && pack.Zone == null) continue;
            var grid = pack.Grid;
            var site = pack.Construction;
            var buildCenter = pack.BuildCenter;
            var claimed = new HashSet<ResinModule>();
            var threats = new List<Vector2i>();
            if (site != null)
            {
                ObserveConstruction(grid, site);
                foreach (var marine in _lookup.GetEntitiesInRange<MarineComponent>(
                             _transform.ToMapCoordinates(Cell(grid, buildCenter)), site == pack.Zone?.Construction ? pack.Zone!.Radius + 10 : 34))
                    if (Transform(marine.Owner).GridUid == grid && TryComp<MobStateComponent>(marine.Owner, out var mob) &&
                        mob.CurrentState == MobState.Alive) threats.Add(PositionOf(marine.Owner));
                if (now >= pack.NextSurvey)
                {
                    pack.NextSurvey = now + TimeSpan.FromSeconds(10);
                    ExpandCompounds(site, now, buildCenter,
                        p => _turf.IsTileBlocked(grid, p, Solid, minIntersectionArea: .001f), p => IsBuildingWall(grid, p));
                }
            }
            var danger = new HashSet<Vector2i>();
            Vector2i? report = null;
            var latest = now - TimeSpan.FromSeconds(5);
            foreach (var id in group)
            {
                var ally = Comp<CMUCasteCoordinationComponent>(id);
                if (ally.LastImpact is {} hit && now - hit.Time < TimeSpan.FromSeconds(6) &&
                    hit.At.MapId == Transform(grid).MapID)
                {
                    var tile = _transform.ToCoordinates(grid, hit.At).Position.Floored();
                    danger.Add(tile);
                    foreach (var side in Steps) danger.Add(tile + side);
                }
                var brain = Comp<CMURunnerCombatComponent>(id);
                if (brain.Target == null || brain.SeenAt <= latest || brain.LastSeen is not {} seen ||
                    seen.EntityId != grid || pack.Zone?.Survey.Ground.Contains(seen.Position.Floored()) != true) continue;
                latest = brain.SeenAt;
                report = seen.Position.Floored();
            }
            // A cave with its own district crew already seeds beyond the zone.
            var spread = site == null || TryComp<CMUPackTerrainComponent>(grid, out var terrainCrew) &&
                terrainCrew.Districts.Count > 0 ? null : AssignWeedCrew(grid, site, group, threats, now);
            var routes = new Dictionary<(int Wing, Vector2i End), List<Vector2i>>();
            var alternate = new HashSet<Vector2i>(danger);
            var contacts = new Dictionary<int, Vector2i>();
            foreach (var uid in group)
            {
                if (Transform(uid).GridUid != grid || Comp<MobStateComponent>(uid).CurrentState != MobState.Alive) continue;
                var member = Comp<CMUAdminXenoComponent>(uid);
                var march = Comp<CMUXenoMarchComponent>(uid);
                var here = PositionOf(uid);
                var delta = (here - pack.Goal).LengthSquared;
                var building = site != null && march.Builder;
                if (site != null && march.Builder && site.Ground.Contains(here))
                {
                    if (march.District == 0) march.District = 1;
                    MonitorWorker(grid, site, uid, march, here, threats, now);
                    if (spread?.Contains(uid) == true) continue;
                    if (AssignModule(uid, grid, site, march, site.LineCrew[0], threats, buildCenter, claimed, now,
                            areaOrder: site == pack.Zone?.Construction)) continue;
                    march.Module = null;
                    march.Panel = march.Work = null;
                    march.Job = "Fortify";
                    march.Route.Clear();
                    continue;
                }

                // Let the normal combat brain handle contact, injuries and
                // retreats. Guards return after pursuit. Assault is one way.
                var patrol = !building && pack.Order == CMUXenoOrder.Release && pack.Zone?.Patrol == true;
                if (!building && pack.Order == CMUXenoOrder.Release && !patrol) continue;
                if (patrol)
                {
                    var posts = pack.Zone!.Posts;
                    Vector2i? contact = null;
                    if (report is {} sighting)
                    {
                        if (!contacts.TryGetValue(member.Wing, out var post))
                            contacts[member.Wing] = post = ApproachPost(pack.Zone.Survey, here, sighting, member.Wing, danger);
                        contact = post;
                    }
                    if (member.PatrolGoal == null || now >= member.NextPatrol || contact != null && member.PatrolGoal != contact)
                    {
                        var index = ((int) (now.TotalSeconds / 18) + member.Wing) % posts.Count;
                        member.PatrolGoal = contact ?? posts[index];
                        member.NextPatrol = now + TimeSpan.FromSeconds(contact == null ? 18 : 5);
                        member.Arrived = false;
                        march.NextRoute = default;
                        march.RallyPost = null;
                    }
                }
                var guard = pack.Order is CMUXenoOrder.Guard or CMUXenoOrder.Fortify or CMUXenoOrder.FallBack;
                if (building || guard && delta >= 49) member.Arrived = false;
                if (member.Arrived)
                {
                    if (march.Route.Count > 0 && Comp<CMURunnerCombatComponent>(uid).Target == null)
                        _packSteering.Unregister(uid);
                    march.Route.Clear();
                    continue;
                }
                if (now < march.NextRoute && march.Route.Count > 0) continue;
                march.NextRoute = now + TimeSpan.FromSeconds(3);
                var goal = building ? buildCenter : patrol ? member.PatrolGoal!.Value : pack.Goal;
                // The final approach assigns a reachable post around the order.
                // For clicks on a wall use the nearest adjacent floor as the anchor.
                var map = Comp<MapGridComponent>(grid);
                if (!PackFloor(grid, map, goal))
                    goal += Steps.FirstOrDefault(d => PackFloor(grid, map, goal + d));
                march.Job = building ? "Approach fortification" : patrol
                    ? report != null ? "Support contact" : "Patrol" : pack.Order.ToString();
                march.Cursor = 0;
                var terrain = TryComp<CMUPackTerrainComponent>(grid, out var cave) && cave.Ground.Count > 0
                    ? cave : building ? site : pack.AssaultTerrain ?? pack.Zone?.Survey ?? site;
                // Use the whole cave when possible. An order outside a survey
                // must go to native navigation, never snap back to its edge.
                if (terrain == null || !terrain.Ground.Contains(here) || !terrain.Ground.Contains(goal))
                {
                    march.Route = [goal];
                    continue;
                }
                var key = (member.Wing, goal);
                if (!routes.TryGetValue(key, out var path) || path.Count == 0 || (here-path[0]).LengthSquared > 36)
                {
                    var costs = member.Wing % 2 == 0 ? danger : alternate;
                    path = BroodRoute(grid, here, goal, costs, terrain);
                    if (!building && pack.Order == CMUXenoOrder.Assault && path.Count > 9 && member.Wing % 3 != 0)
                    {
                        var post = ApproachPost(terrain, here, goal, member.Wing, danger);
                        if (post != goal)
                        {
                            var flank = BroodRoute(grid, here, post, costs, terrain);
                            var last = BroodRoute(grid, post, goal, danger, terrain);
                            if (flank.Count > 0 && last.Count > 0 && flank.Count + last.Count <= path.Count + 15 &&
                                flank.Count(p => danger.Contains(p)) + last.Count(p => danger.Contains(p)) <= path.Count(p => danger.Contains(p)))
                            {
                                flank.AddRange(last.Skip(1));
                                path = flank;
                            }
                        }
                    }
                    routes[key] = path;
                    if (member.Wing % 2 == 0)
                        foreach (var tile in path.Skip(3).SkipLast(4)) alternate.Add(tile);
                }
                march.Route = path.Count == 0 ? [goal] : new List<Vector2i>(path);
            }
        }
    }
}
