using System.Linq;
using System.Numerics;
using Content.Server.CMU14.Xenomorphs.Packs;
using Content.Shared._RMC14.Xenonids.Construction;
using Content.Shared.DoAfter;
using Content.Shared.Doors.Components;
using Robust.Shared.Map;
using Robust.Shared.Maths;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMUCasteCoordinationComponent
{
    public string PlantAction = "ActionXenoPlantWeeds";
    public TimeSpan ReserveUntil;
    public string? PanelPlan;
}

public sealed partial class CMURunnerCombatSystem
{
    private static readonly Vector2i[] PanelSteps = [new(1, 0), new(-1, 0), new(0, 1), new(0, -1)];

    // Require a local detour between every open approach after placing a panel.
    // Four-way connectivity excludes gaps that only touch at a blocked corner.
    public static bool LeavesDetour(Vector2i site, Func<Vector2i, bool> open)
    {
        var todo = new Queue<Vector2i>();
        var seen = new HashSet<Vector2i> { site };
        foreach (var step in PanelSteps)
        {
            var start = site + step;
            if (!open(start)) continue;
            seen.Add(start);
            todo.Enqueue(start);
            break;
        }
        while (todo.TryDequeue(out var tile))
        {
            foreach (var step in PanelSteps)
            {
                var next = tile + step;
                if (Math.Abs(next.X - site.X) > 2 || Math.Abs(next.Y - site.Y) > 2 ||
                    seen.Contains(next) || !open(next)) continue;
                seen.Add(next);
                todo.Enqueue(next);
            }
        }
        foreach (var step in PanelSteps)
            if (!seen.Contains(site + step) && open(site + step)) return false;
        return seen.Count >= 4;
    }

    // Match each mirrored footprint against the current floor. Existing
    // panels count as completed work. Commit only the next useful tile.
    private static readonly (string Name, Vector2i[] Cells)[] PanelLayouts =
    [
        ("wing", [new(0, 1), new(0, 2)]),
        ("elbow", [new(0, 1), new(0, 2), new(-1, 2)]),
        ("stagger", [new(0, 1), new(-1, 2)]),
        ("shoulder", [new(0, 1)]),
    ];

    // Staggered returns shelter the recovery node from oblique fire. The
    // mirrored halves leave the center open for withdrawing allies.
    private static readonly (string Name, Vector2i[] Cells)[] DistrictLayouts =
    [
        ("hook", [new(0,1), new(0,2), new(-1,2)]),
        ("offset return", [new(0,1), new(-1,2), new(-2,2)]),
        ("wing", [new(0,1), new(0,2)]),
        ("stagger", [new(0,1), new(-1,2)]),
    ];

    private bool TryBatteryPanel(EntityUid uid, CMUCasteCoordinationComponent member, CasteBombard plan,
        Vector2 threat, EntityCoordinates here, TimeSpan now)
    {
        if (!TryComp<XenoConstructionComponent>(uid, out var builder) ||
            _resin.GetBuildableVariant((uid, builder), "WallXenoResin") is not {} wall) return false;
        var from = plan.Origin.Position;
        var direction = Bearing(threat - from);
        var exit = Bearing(plan.Aim.Position - from);
        var (layer, mask) = _physics.GetHardCollision(uid);
        EntityCoordinates Tile(Vector2i tile) => new(here.EntityId, tile.X + 0.5f, tile.Y + 0.5f);
        bool Open(Vector2i tile) => OpenReturnFloor(_path.GetPoly(Tile(tile)), here.EntityId, layer, mask);
        // Only block a real off-axis rifle lane. The direct line must remain
        // open until the slow projectile has passed the builder.
        if (Vector2.Dot(direction, exit) > 0.95f) return false;
        for (var distance = 1.25f; distance < 3.5f; distance += 0.5f)
        {
            var tile = (from + direction * distance).Floored();
            var at = Tile(tile);
            var delta = at.Position - from;
            if (Math.Abs(Vector2.Dot(delta, new Vector2(-exit.Y, exit.X))) < 1 ||
                !InterceptsLane(threat, from, at.Position) || !Open(tile) ||
                TryComp<CMUPackTerrainComponent>(here.EntityId, out var nav) && nav.NoResin.Contains(tile) ||
                _resin.CheckSecreteOnTile((uid, builder), wall, at, true, true, false, true) != XenoSecreteTileResult.Allowed ||
                _lookup.GetEntitiesInRange<DoorComponent>(_xform.ToMapCoordinates(at), 1.5f).Count > 0 ||
                !LeavesDetour(tile, Open)) continue;
            _steering.Unregister(uid);
            if (!_resin.TryStartSecrete((uid, builder), wall, at)) continue;
            member.NextWall = now + TimeSpan.FromSeconds(3);
            member.WallSite = at;
            member.PanelPlan = "Boiler side cover";
            return true;
        }
        return false;
    }

    private bool BuildScreen(EntityUid uid, CMURunnerCombatComponent brain, XenoConstructionComponent builder,
        CMUCasteCoordinationComponent a, EntityCoordinates here, EntityCoordinates home, Vector2 axis,
        float advance, TimeSpan now, Vector2i? exact = null)
    {
        a.NextWall = now + TimeSpan.FromSeconds(0.75);
        if (_resin.GetBuildableVariant((uid, builder), "WallXenoResin") is not {} wall) return false;
        var forward = advance > 0;
        var depth = forward ? Math.Clamp(advance - 2.8f, 1.5f, 9) : 2;
        var anchor = home.Position + axis * depth;
        if (Vector2.DistanceSquared(anchor, here.Position) > 36) return false;
        var side = new Vector2(-axis.Y, axis.X);
        var heading = Math.Abs(axis.X) >= Math.Abs(axis.Y)
            ? new Vector2i(Math.Sign(axis.X), 0) : new Vector2i(0, Math.Sign(axis.Y));
        var across = new Vector2i(-heading.Y, heading.X);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var center = _xform.ToMapCoordinates(new EntityCoordinates(here.EntityId, anchor));
        var walls = new HashSet<Vector2i>();
        var reserved = new HashSet<Vector2i>();
        var avoid = new HashSet<Vector2i>();
        var threats = new Dictionary<EntityUid, MapCoordinates>();
        var shelter = new List<MapCoordinates> { _xform.ToMapCoordinates(home) };
        foreach (var panel in _lookup.GetEntitiesInRange<XenoConstructionMinRangeComponent>(center, 7))
        {
            var pos = _xform.GetMoverCoordinates(panel.Owner);
            if (pos.EntityId == here.EntityId &&
                MetaData(panel.Owner).EntityPrototype?.ID is "WallXenoResin" or "WallXenoResinThick" &&
                _coordinationHive.FromSameHive(uid, panel.Owner))
                walls.Add(pos.Position.Floored());
        }
        foreach (var door in _lookup.GetEntitiesInRange<DoorComponent>(center, 5))
        {
            var tile = _xform.GetMoverCoordinates(door.Owner).Position.Floored();
            avoid.Add(tile);
            foreach (var step in PanelSteps) avoid.Add(tile + step);
        }
        foreach (var other in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(center, 10))
        {
            if (!_mob.IsAlive(other.Owner)) continue;
            var ally = other.Comp;
            if (other.Owner != uid && ally.WallSite is {} site && site.EntityId == here.EntityId &&
                (now < ally.ReserveUntil || HasComp<ActiveDoAfterComponent>(other.Owner)))
                reserved.Add(site.Position.Floored());
            avoid.Add(_xform.GetMoverCoordinates(other.Owner).Position.Floored());
            if (ally.Nest != a.Nest) continue;
            foreach (var (shooter, at, seen) in ally.RecentRifles)
                if (now - seen <= TimeSpan.FromSeconds(4) && at.MapId == center.MapId)
                    threats[shooter] = at;
            if (ally.Withdrawing || ally.Bombarding)
                shelter.Add(_xform.GetMapCoordinates(other.Owner));
            if (ally.Builder) continue;
            foreach (var point in ally.Trail)
                if (point.EntityId == here.EntityId) avoid.Add(point.Position.Floored());
        }

        EntityCoordinates Tile(Vector2i p) => new(here.EntityId, p.X + 0.5f, p.Y + 0.5f);
        var floor = new Dictionary<Vector2i, bool>();
        bool Open(Vector2i tile)
        {
            if (floor.TryGetValue(tile, out var ok)) return ok;
            return floor[tile] = !walls.Contains(tile) && !reserved.Contains(tile) &&
                OpenReturnFloor(_path.GetPoly(Tile(tile)), here.EntityId, layer, mask);
        }

        // Favor a panel that actually interrupts a rifle lane to a resting
        // or withdrawing ally. Existing hard cover already protects that lane.
        var lanes = new List<(Vector2 From, Vector2 To)>();
        foreach (var gun in threats.Values)
        foreach (var ally in shelter)
            if (gun.InRange(ally, 10) && !HasBallisticCover(gun, ally))
                lanes.Add((_xform.ToCoordinates(here.EntityId, gun).Position, _xform.ToCoordinates(here.EntityId, ally).Position));

        var district = TryComp<CMUXenoMarchComponent>(uid,out var duty) && duty.District > 0;
        TryComp<CMUPackTerrainComponent>(here.EntityId,out var nav);
        bool Protected(Vector2i tile) => avoid.Contains(tile) || nav?.NoResin.Contains(tile) == true;
        var candidates = new Dictionary<Vector2i, (float Score, string Name)>();
        for (var shift = -1; shift <= 1; shift++)
        for (var mirror = -1; mirror <= 1; mirror += 2)
        foreach (var (name, cells) in district ? DistrictLayouts : PanelLayouts)
        {
            var built = 0;
            Vector2i? first = null;
            var fits = true;
            foreach (var offset in cells)
            {
                var tile = anchor.Floored() + heading * (shift + offset.X) + across * (mirror * offset.Y);
                if (walls.Contains(tile)) { built++; continue; }
                var pos = Tile(tile);
                var delta = pos.Position - home.Position;
                var along = Vector2.Dot(delta, axis);
                if (along < 0.8f || forward && along > advance - 1 || Vector2.Dot(delta, side) * mirror < 0.75f ||
                    Protected(tile) || !Open(tile) || _weeds.GetWeedsOnFloor(pos) is not {} weed ||
                    !_coordinationHive.FromSameHive(uid, weed) || _weeds.GetWeedsOnFloor(pos, true) != null)
                {
                    fits = false;
                    break;
                }
                first ??= tile;
            }
            if (!fits || first is not {} panel) continue;
            var nearby = 0;
            foreach (var p in walls)
                if ((p - panel).LengthSquared <= 9) nearby++;
            if (nearby >= (district ? 6 : 4) || built == 0 &&
                walls.Any(p => (p - panel).LengthSquared <= 2)) continue;
            var distance = Vector2.Distance(Tile(panel).Position, here.Position);
            var score = built * 5 - Math.Abs(shift) - distance * 0.35f + (cells.Length == 2 ? 2 : cells.Length == 3 ? 1 : 0);
            if (district)
            {
                // Favor a connected return anchored to stone. Reuse any
                // surviving cells before initiating a different footprint.
                var tail = anchor.Floored()+heading*(shift+cells[^1].X)+across*(mirror*cells[^1].Y);
                score += cells.Length*3 + built*4;
                if (nav != null && !nav.Ground.Contains(tail+across*mirror)) score += 5;
            }
            foreach (var (gun, ally) in lanes)
                if (InterceptsLane(gun, ally, Tile(panel).Position)) score += 8;
            if (a.ReserveUntil > now && a.WallSite == Tile(panel)) score += 3;
            if (!candidates.TryGetValue(panel, out var old) || score > old.Score)
                candidates[panel] = (score, name);
        }
        if (exact is {} pin && !Protected(pin) && Open(pin) &&
            !walls.Contains(pin) && walls.Count(p => (p-pin).LengthSquared <= 9) < 4 &&
            _weeds.GetWeedsOnFloor(Tile(pin)) is {} mat && _coordinationHive.FromSameHive(uid, mat) &&
            _weeds.GetWeedsOnFloor(Tile(pin), true) == null)
            candidates[pin] = (float.MaxValue, "Queen pin");
        foreach (var (tile, plan) in candidates.OrderByDescending(c => c.Value.Score))
        {
            var target = Tile(tile);
            var result = _resin.CheckSecreteOnTile((uid, builder), wall, target, true, true, false, true);
            if (result is not (XenoSecreteTileResult.Allowed or XenoSecreteTileResult.OutOfRange) ||
                !LeavesDetour(tile, Open)) continue;
            if (result == XenoSecreteTileResult.OutOfRange)
            {
                if (VisibleRifle(uid, 7, out _) || Vector2.DistanceSquared(target.Position, here.Position) > 16)
                    continue;
                var stand = target.Offset(Bearing(here.Position - target.Position));
                if (!ClearReturnStep(uid, here, stand, layer, mask)) continue;
                Move(uid, stand, 0.35f);
                a.NextWall = now + TimeSpan.FromSeconds(0.25);
                a.ReserveUntil = now + TimeSpan.FromSeconds(0.5);
            }
            else
            {
                _steering.Unregister(uid);
                if (!_resin.TryStartSecrete((uid, builder), wall, target)) continue;
                a.NextWall = now + TimeSpan.FromSeconds(forward || district ? 3 : 7);
                a.ReserveUntil = default;
                brain.Decision = RunnerDecision.BuildingCover;
            }
            a.WallSite = target;
            a.PanelPlan = (district ? duty!.Job+" " : forward ? "front " : "nest ") + plan.Name;
            brain.PlanReason = (result == XenoSecreteTileResult.Allowed ? "Grow " : "Move to build ") + a.PanelPlan;
            return true;
        }
        return false;
    }
}
