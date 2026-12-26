using System.Numerics;
using Content.Server.CMU14.Xenomorphs.Packs;
using Content.Server.NPC.Components;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Lunge;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared.DoAfter;
using Content.Shared.Stunnable;
using Robust.Shared.Map;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMUCasteCoordinationComponent
{
    public TimeSpan NextScatter, ScatterUntil;
    public (MapCoordinates Rifle, MapCoordinates Impact, TimeSpan Time)? Burst;
    public EntityCoordinates? ScatterStep;
}

public sealed partial class CMURunnerCombatSystem
{
    // Take one snapshot per search. Actual steering doubles as a reservation:
    // abandoned plans and hypothetical gas/attack previews never own floor.
    private List<Vector2>? NearbyPosts(EntityUid uid, EntityCoordinates here, EntityUid? partner = null)
    {
        if (!HasComp<CMUCasteCoordinationComponent>(uid)) return null;
        List<Vector2>? posts = null;
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.ToMapCoordinates(here), 10))
        {
            var id = ally.Owner;
            if (id == uid || id == partner || !_mob.IsAlive(id) || !_coordinationHive.FromSameHive(uid, id))
                continue;
            var at = _xform.GetMoverCoordinates(id);
            if (at.EntityId != here.EntityId) continue;
            (posts ??= new()).Add(at.Position);
            if (HasComp<ActorComponent>(id)) continue;
            if (TryComp<NPCSteeringComponent>(id, out var steering) && steering.Status == SteeringStatus.Moving &&
                steering.Coordinates.EntityId == here.EntityId)
                posts.Add(steering.Coordinates.Position);
            if (ally.Comp.Pincer is {} split && split.Deadline > _time.CurTime && split.Lane(id).EntityId == here.EntityId)
                posts.Add(split.Lane(id).Position);
        }
        return posts;
    }

    // A narrow doorway can be the only usable exit. Keep the cost finite,
    // and count the nearest claim only, so a crowd cannot outweigh hard cover.
    private static float Crowding(List<Vector2>? posts, Vector2 point)
    {
        if (posts == null) return 0;
        var nearest = 6.25f;
        foreach (var post in posts)
            nearest = Math.Min(nearest, Vector2.DistanceSquared(point, post));
        return Math.Max(0, 1 - nearest) * 4 + (6.25f - nearest) * 0.4f;
    }

    // A burst into the front of a stack also warns the bodies behind it.
    // Only share the observed origin and impact, never a live target.
    private void WarnFiringLane(EntityUid uid, CMUCasteCoordinationComponent a, MapCoordinates rifle,
        MapCoordinates impact, TimeSpan now)
    {
        if (a.Burst is {} previous && now - previous.Time < TimeSpan.FromSeconds(.25)) return;
        a.Burst = (rifle, impact, now);
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(impact, 2))
        {
            if (ally.Owner == uid || !_mob.IsAlive(ally.Owner) || !_coordinationHive.FromSameHive(uid, ally.Owner))
                continue;
            ally.Comp.Burst = a.Burst;
        }
    }

    // Leave a crowded impact site on a burst, without cancelling a committed
    // attack, emergency withdrawal, construction channel or covering duty.
    private bool BreakFiringLane(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent a, TimeSpan now)
    {
        if (a.ScatterStep == null && (now < a.NextScatter || a.Burst is not {} burst ||
            now - burst.Time > TimeSpan.FromSeconds(.7))) return false;
        if (a.BreachTarget != null || a.Withdrawing || a.Bombarding || a.BracedForBattery || a.Guarding != null || a.BatteryDuty ||
            a.Escort != null || a.Finish != null || a.Pincer != null || a.Strike?.Assault != null ||
            a.PressingContact || brain.EscapePoint != null || brain.Disengaging || brain.TackleTarget != null ||
            HasComp<ActiveDoAfterComponent>(uid) || HasComp<StunnedComponent>(uid) ||
            HasComp<XenoRestingComponent>(uid) || HasComp<XenoLeapingComponent>(uid) ||
            HasComp<XenoActiveLungeComponent>(uid))
        {
            a.ScatterStep = null;
            return false;
        }

        var here = _xform.GetMoverCoordinates(uid);
        var origin = _xform.ToMapCoordinates(here);
        if (brain.Target is {} target && !TerminatingOrDeleted(target) && _mob.IsAlive(target) &&
            origin.InRange(_xform.GetMapCoordinates(target), 2.5f))
        {
            a.ScatterStep = null;
            return false;
        }
        if (a.ScatterStep is {} step)
        {
            if (now < a.ScatterUntil && step.EntityId == here.EntityId &&
                Vector2.DistanceSquared(here.Position, step.Position) > .16f &&
                TryComp<NPCSteeringComponent>(uid, out var move) && move.Coordinates == step &&
                move.Status == SteeringStatus.Moving && _steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(step)))
                return true;
            a.ScatterStep = null;
            brain.NextThink = now;
            return false;
        }

        a.NextScatter = now + TimeSpan.FromSeconds(.3);
        if (a.Burst is not {} hit || !origin.InRange(hit.Impact, 2) ||
            HasBallisticCover(hit.Rifle, origin)) return false;
        var posts = NearbyPosts(uid, here);
        if (posts == null || !posts.Exists(p => Vector2.DistanceSquared(p, here.Position) < 2.25f)) return false;

        var forward = Bearing(_xform.ToCoordinates(here.EntityId, hit.Rifle).Position - here.Position);
        var side = new Vector2(-forward.Y, forward.X);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var best = float.MaxValue;
        ReadOnlySpan<float> widths = [1.5f, -1.5f, 2.5f, -2.5f, 3.5f, -3.5f];
        foreach (var width in widths)
        for (var depth = -1; depth <= 1; depth++)
        {
            var point = here.Offset(width * side + depth * forward);
            var cost = Crowding(posts, point.Position);
            if (cost > 2.2f || !ClearReturnStep(uid, here, point, layer, mask)) continue;
            var world = _xform.ToMapCoordinates(point);
            cost += MathF.Abs(width) * .4f + Math.Abs(depth) * .25f;
            if (!HasBallisticCover(hit.Rifle, world)) cost += 5;
            foreach (var (_, rifle, seen) in a.RecentRifles)
            {
                if (now - seen < TimeSpan.FromSeconds(2) && rifle.MapId == world.MapId &&
                    rifle != hit.Rifle && !HasBallisticCover(rifle, world)) cost += 5;
            }
            if (cost >= best) continue;
            best = cost;
            a.ScatterStep = point;
        }
        if (a.ScatterStep is not {} goal) return false;
        a.ScatterUntil = now + TimeSpan.FromSeconds(.55);
        a.NextScatter = now + TimeSpan.FromSeconds(1.6);
        if (brain.Target is {} enemy && !TerminatingOrDeleted(enemy) && _mob.IsAlive(enemy) &&
            CanHunt(uid, enemy) && _interaction.InRangeUnobstructed(uid, enemy, 10))
            AttackOnExit(uid, brain, enemy, true, now);
        brain.Decision = RunnerDecision.Recovering;
        brain.PlanReason = "Split off the crowded firing lane";
        Move(uid, goal, .2f, immediate: true);
        return true;
    }

    // Preserve a lane along shared paths. Test only short, clear forward
    // steps so a narrow turn still uses the original pathfinder waypoint.
    private EntityCoordinates MarchLane(EntityUid uid, EntityCoordinates here, EntityCoordinates waypoint)
    {
        var delta = waypoint.Position - here.Position;
        if (delta.LengthSquared() < 4) return waypoint;
        var posts = NearbyPosts(uid, here);
        if (posts == null) return waypoint;
        var forward = Bearing(delta);
        var side = new Vector2(-forward.Y, forward.X);
        var ahead = here.Offset(forward * Math.Min(3, delta.Length()));
        var best = Crowding(posts, ahead.Position);
        if (best == 0) return waypoint;

        var (layer, mask) = _physics.GetHardCollision(uid);
        var goal = waypoint;
        for (var width = -2; width <= 2; width++)
        {
            if (width == 0) continue;
            var step = ahead.Offset(side * width);
            var cost = Crowding(posts, step.Position) + Math.Abs(width) * .6f;
            if (cost >= best || !ClearReturnStep(uid, here, step, layer, mask) ||
                !ClearReturnStep(uid, step, ahead, layer, mask)) continue;
            best = cost;
            goal = step;
        }
        return goal;
    }

    // Keep the shared long-distance path, but fan out on the last few strides.
    // A member keeps its place until the goal changes or the way closes.
    private bool StageAtRally(EntityUid uid, CMURunnerCombatComponent brain, CMUXenoMarchComponent march,
        EntityCoordinates here, Vector2i end)
    {
        var center = new EntityCoordinates(here.EntityId, end.X + .5f, end.Y + .5f);
        if (Vector2.DistanceSquared(here.Position, center.Position) > 49) return false;
        var (layer, mask) = _physics.GetHardCollision(uid);
        if (march.RallyCenter != center || march.RallyPost is not {} old ||
            !ClearReturnStep(uid, here, old, layer, mask))
        {
            march.RallyCenter = center;
            march.RallyPost = null;
            if (!ClearReturnStep(uid, here, center, layer, mask)) return false;
            var posts = NearbyPosts(uid, here);
            var best = float.MaxValue;
            for (var ring = 0; ring <= 4; ring++)
            for (var x = -ring; x <= ring; x++)
            for (var y = -ring; y <= ring; y++)
            {
                if (Math.Max(Math.Abs(x), Math.Abs(y)) != ring) continue;
                var radius = x*x + y*y;
                if (radius > 16) continue;
                var at = center.Offset(new Vector2(x, y));
                var score = radius * .09f + Vector2.Distance(here.Position, at.Position) * .12f +
                            Crowding(posts, at.Position);
                if (score >= best || !OpenReturnFloor(_path.GetPoly(at), here.EntityId, layer, mask) ||
                    !ClearReturnStep(uid, here, at, layer, mask)) continue;
                best = score;
                march.RallyPost = at;
            }
        }
        if (march.RallyPost is not {} post) return false;
        brain.PlanReason = "Spread around the rally point";
        if (Vector2.DistanceSquared(post.Position, here.Position) > .16f)
            Move(uid, post, .25f);
        else
        {
            brain.Decision = RunnerDecision.WaitingForBackup;
            _steering.Unregister(uid);
            if (TryComp<CMUAdminXenoComponent>(uid, out var admin)) admin.Arrived = true;
        }
        return true;
    }
}
