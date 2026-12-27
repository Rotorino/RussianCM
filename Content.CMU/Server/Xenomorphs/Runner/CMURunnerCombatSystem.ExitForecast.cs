using System.Numerics;
using Content.Server.CMU14.Xenomorphs.Packs;
using Content.Shared.Movement.Components;
using Content.Shared.Physics;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;
using Robust.Shared.Maths;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMUCasteCoordinationComponent
{
    public EntityUid? FallbackNest;
    public CasteReturnRoute? ExitPreview;
    public TimeSpan PreviewAt;
    public bool RefusedEntry, NeedsMeleeCover;
    public float ReturnCost;
}

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private SharedMapSystem _exitMaps = default!;

    // Newly created grids can lack navigation polygons for a few ticks.
    // Only permit a directly verified short return to the weed source.
    private void DirectNestExit(EntityUid uid, EntityCoordinates landing, EntityCoordinates home,
        CasteReturnRoute route, int mask)
    {
        var delta = home.Position - landing.Position;
        var grid = home.EntityId;
        if (landing.EntityId != grid || delta.LengthSquared() > 16 ||
            !TryComp<MapGridComponent>(grid, out var map) ||
            Vector2.DistanceSquared(_xform.GetMoverCoordinates(uid).Position, home.Position) > 1.21f ||
            !_steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(landing)) ||
            !_interaction.InRangeUnobstructed(_xform.ToMapCoordinates(landing), _xform.ToMapCoordinates(home),
                0, (CollisionGroup) mask, e => !Transform(e).Anchored)) return;
        TryComp<CMUPackTerrainComponent>(grid, out var nav);
        var samples = Math.Max(1, (int) MathF.Ceiling(delta.Length() * 6));
        for (var i = 0; i <= samples; i++)
        {
            var point = landing.Offset(delta * (i / (float) samples));
            var cell = point.Position.Floored();
            if (!_exitMaps.TryGetTileRef(grid, map, cell, out var tile) || tile.Tile.IsEmpty ||
                nav?.Lava.Contains(cell) == true) return;
        }
        route.Steps.Add(home);
        route.Shelter = home;
    }

    // Spending a movement skill means we must be able to walk back.
    // Keep the hypothetical path separate from live withdrawal steering.
    private bool CanReturnFromAttack(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target)
    {
        if (!TryComp<CMUCasteCoordinationComponent>(uid, out var a) || a.Withdrawing ||
            !_thresholds.TryGetIncapThreshold(uid, out var limit)) return true;
        var now = _time.CurTime;
        var landing = _xform.GetMoverCoordinates(target);
        if (a.Nest == null && a.FallbackNest is {} lastNode && now < a.FindNestAt)
        {
            // A stalled withdrawal releases the squad assignment for a
            // few seconds. Revalidate the old node before spending a leap.
            if (TerminatingOrDeleted(lastNode) || !_coordinationHive.FromSameHive(uid, lastNode) ||
                _xform.GetMoverCoordinates(lastNode).EntityId != landing.EntityId ||
                _weeds.GetWeedsOnFloor(_xform.GetMoverCoordinates(lastNode), true) != lastNode)
                return false;
            a.Nest = lastNode;
            a.FallbackNest = null;
            a.ReturnRoute = null;
            a.NextSupport = now;
        }
        if (a.Nest is not {} node || TerminatingOrDeleted(node)) return true;
        var home = _xform.GetMoverCoordinates(node);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var guns = new List<MapCoordinates>(8);
        var route = new CasteReturnRoute();
        PlanReturn(uid, a, route, landing, home, layer, mask, now, guns);
        if (route.Shelter == null && _path.GetPoly(landing) == null)
            DirectNestExit(uid, landing, home, route, mask);
        route.Steps.Insert(0, landing);
        a.ExitPreview = route;
        a.PreviewAt = now;
        a.ReturnCost = 1;
        if (route.Shelter != null)
        {
            var gas = NearbyGas(landing);
            var partner = MeleeAtLanding(uid, target, a);
            var screened = a.Strike?.Screen is {} plan && now - plan.Started < TimeSpan.FromSeconds(12) &&
                plan.Screens(gas, plan.Origin.Position);
            // Leave room for steering around corners and colliding bodies.
            var shortExit = Vector2.DistanceSquared(landing.Position, home.Position) <= 16 &&
                !HasBallisticCover(_xform.ToMapCoordinates(landing), _xform.ToMapCoordinates(home));
            var speed = Math.Max(1, Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed *
                (shortExit || screened ? 1 : 0.88f));
            var previous = landing;
            var rate = FireAt(landing);
            // Budget for contact and recovery before movement. A quiet
            // approach is no evidence that an exposed escape is safe.
            var damage = Math.Max(rate, IncomingRate(brain.IncomingHits, now)) * (shortExit ? 0.30f : 0.44f);
            // Pursuing rifles can keep the exit under fire past the first
            // corner. Carry a fraction of the peak rate across a short
            // break in sight instead of assuming instant safety there.
            var pursuit = 0f;
            for (var i = 1; i < route.Steps.Count; i++)
            {
                var next = route.Steps[i];
                var nextRate = FireAt(next);
                var seconds = Vector2.Distance(previous.Position, next.Position) / speed;
                var visible = (rate + nextRate) * 0.5f;
                pursuit = Math.Max(visible, pursuit * MathF.Exp(-seconds / (screened || shortExit ? 0.18f : 0.55f)));
                damage += Math.Max(visible, pursuit) * seconds;
                previous = next;
                rate = nextRate;
            }
            a.ReturnCost = damage / Math.Max(1, limit.Value.Float());

            float FireAt(EntityCoordinates point)
            {
                var world = _xform.ToMapCoordinates(point);
                var sum = 0f;
                foreach (var gun in guns)
                {
                    if (!gun.InRange(world, 10.5f) || HasBallisticCover(gun, world)) continue;
                    var obscured = gas.Count > 0 &&
                        BoilerGas.Obscures(gas, _xform.ToCoordinates(point.EntityId, gun).Position, point.Position);
                    sum += obscured ? 21 : gun.InRange(world, 4) ? 100 : 70;
                }
                return sum * (partner ? 0.72f : 1) * (screened ? 0.65f : 1);
            }
        }

        // Lunge spends the Warrior's mobility on the way in. In a
        // costly lane, reserve one more burst unless a melee fighter can
        // actually reach this target. Gas and a shooter at the corner
        // already influence the forecast and cannot intercept a pursuer.
        var cost = WoundFraction(uid) + a.ReturnCost;
        a.NeedsMeleeCover = route.Shelter != null && cost is >= 0.60f and < 0.82f &&
            TryComp<CMUCasteCombatComponent>(uid, out var kit) && kit.Opener?.Id == "ActionXenoLunge" &&
            !HasEntryPartner(uid, target, a, now) && !CanPickOff(uid, target, now);
        a.RefusedEntry = route.Shelter == null || cost >= 0.82f || a.NeedsMeleeCover;
        if (!a.RefusedEntry) return true;
        a.BreakApproach = true;
        a.NextSupport = now;
        brain.PlanReason = route.Shelter == null ? "No route from the landing to friendly weeds" :
            a.NeedsMeleeCover ? "Preserve the exit until a melee partner can reach the rifle" :
            "Too much rifle exposure on the way back";
        return false;
    }
}
