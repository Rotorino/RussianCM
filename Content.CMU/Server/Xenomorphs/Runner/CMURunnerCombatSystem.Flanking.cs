using System.Numerics;
using Content.Server.NPC.Components;
using Content.Server.NPC.Pathfinding;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared.Movement.Components;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    private static Vector2 Bearing(Vector2 offset) =>
        offset.LengthSquared() < 0.001f ? Vector2.Zero : Vector2.Normalize(offset);

    // Coordinates and facing come from the last sighting. Recheck the actual marine before attacking.
    private bool FindOpening(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        MapCoordinates here, bool visible, bool observed, TimeSpan now)
    {
        if (brain.LastSeen is not {} seen || now - brain.SeenAt > TimeSpan.FromSeconds(10))
        {
            Stop(uid, brain);
            return false;
        }
        var threat = _xform.ToMapCoordinates(seen);
        var cautious = _damage.GetTotalDamage(uid).Float() >= brain.ShortPassDamage;
        if (brain.FlankDestination is {} destination)
        {
            var end = _xform.ToMapCoordinates(destination);
            var offset = here.Position - threat.Position;
            var bearing = Bearing(offset);
            var aiming = observed && IsWatching(target, offset);
            // A player can see in every direction. Count time in the open regardless of facing.
            // A momentary turn leaves time to finish a short crossing or reach the next wall.
            if (HasBallisticCover(threat, here))
                brain.ExposedSince = null;
            else
                brain.ExposedSince ??= now;

            // The staging point is a route hint. Strike from nearby floor as soon as the lane opens.
            var nearLaunch = here.InRange(end, 2f);
            var distanceToMarine = offset.Length();
            var alignment = Vector2.Dot(bearing, Bearing(end.Position - threat.Position));
            var onApproach = GoodApproach(brain, offset) && (alignment > 0.72f || brain.AdjustedFlank ||
                now >= brain.ProgressDeadline || !end.InRange(threat, 5f));
            if (visible && !aiming && (nearLaunch || onApproach) && _melee.TryGetWeapon(uid, out _, out var weapon))
            {
                var reach = _range.GetUserLightAttackRange(uid, target, weapon);
                if (distanceToMarine > reach && (nearLaunch || alignment > 0.9f ||
                    TryComp<XenoLeapComponent>(uid, out var leap) && distanceToMarine <= (float) leap.Range) &&
                    TryOpeningPounce(uid, brain, target, offset, false, now))
                    return false;
                if (weapon.NextAttack <= now && (distanceToMarine <= reach || nearLaunch && distanceToMarine <= reach + CounterStep &&
                    _steering.CanMoveStraightTo(uid, here.Offset(-bearing * (distanceToMarine - reach + 0.05f)))))
                {
                    brain.NeedsNewApproach = false;
                    brain.PassBearing = bearing;
                    ClearManeuver(brain);
                    return true;
                }
            }
            if (brain.FlankRoute.TryPeek(out var waypoint) && here.InRange(_xform.ToMapCoordinates(waypoint), 0.95f))
            {
                brain.FlankRoute.Dequeue();
                brain.BestWaypointDistance = float.PositiveInfinity;
            }
            var next = brain.FlankRoute.TryPeek(out var leg) ? leg : destination;
            var distance = Vector2.Distance(here.Position, _xform.ToMapCoordinates(next).Position);
            if (distance + 0.25f < brain.BestWaypointDistance)
            {
                brain.BestWaypointDistance = distance;
                brain.ProgressDeadline = now + TimeSpan.FromSeconds(1.25);
            }

            var prolongedExposure = brain.ExposedSince is {} exposed &&
                (now - exposed).TotalSeconds >= (aiming ? 0.55 : 1.2);
            var arrived = here.InRange(end, 0.65f) && brain.FlankRoute.Count == 0;
            if (!arrived && !prolongedExposure && now < brain.ReassessAt && now < brain.ProgressDeadline &&
                (end.InRange(threat, 6f) || !cautious && end.InRange(threat, (here.Position - threat.Position).Length() + 1f)) &&
                TryComp<NPCSteeringComponent>(uid, out var steer) && steer.Status != SteeringStatus.NoPath)
            {
                Move(uid, next, 0.35f);
                return false;
            }
            var canAdjust = arrived && !brain.AdjustedFlank && !aiming && !prolongedExposure;
            ClearManeuver(brain);
            var adjusted = canAdjust && PlanFlank(uid, brain, target, threat, now, end);
            brain.RejectedFlanks.RemoveAll(lane => lane.Until <= now);
            brain.RejectedFlanks.Add((end, threat, Bearing(end.Position - threat.Position), now + TimeSpan.FromSeconds(8)));
            if (adjusted)
                return false;
            if ((prolongedExposure || aiming) && (cautious || brain.TookHit || now < brain.PursuitUntil))
            {
                brain.HoldAfterFailedPassUntil = now + brain.BreakContactTime * 2;
                brain.Decision = RunnerDecision.SeekingCover;
                BeginManeuver(uid, brain, target, now);
                return false;
            }
        }

        if (brain.Decision == RunnerDecision.WaitingForOpening && now < brain.ReassessAt)
            return false;
        if (PlanFlank(uid, brain, target, threat, now))
            return false;

        // Keep shelter if the available attack lanes are watched or repeat the last pass.
        if (CoverAt(threat, here) == 0 && visible && brain.Decision != RunnerDecision.Recovering)
        {
            brain.Decision = RunnerDecision.SeekingCover;
            BeginManeuver(uid, brain, target, now);
        }
        else
        {
            _steering.Unregister(uid);
            brain.Decision = RunnerDecision.WaitingForOpening;
            brain.ReassessAt = now + TimeSpan.FromSeconds(0.8);
        }
        return false;
    }

    private static bool GoodApproach(CMURunnerCombatComponent brain, Vector2 offset)
    {
        var bearing = Bearing(offset);
        return bearing != Vector2.Zero && Vector2.Dot(brain.LastSeenFacing, bearing) <= 0.55f &&
            Vector2.Dot(brain.LastAttackBearing, bearing) < 0.55f;
    }

    private bool PlanFlank(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        MapCoordinates threat, TimeSpan now, MapCoordinates? adjustFrom = null)
    {
        var here = _xform.GetMoverCoordinates(uid);
        var enemy = _xform.ToCoordinates(here.EntityId, threat).Position;
        var (layer, mask) = _physics.GetHardCollision(uid);
        var parents = new Dictionary<PathPoly, PathPoly>();
        var cautious = _damage.GetTotalDamage(uid).Float() >= brain.ShortPassDamage;
        var reach = _melee.TryGetWeapon(uid, out _, out var weapon) ? _range.GetUserLightAttackRange(uid, target, weapon) : 1f;
        var sprint = Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed;
        var strikeRange = ReadyLeap(uid) != null && TryComp<XenoLeapComponent>(uid, out var leap) ? (float) leap.Range : reach;
        var floor = ReachableFloor(here, layer, mask, parents, enemy, threat, cautious ? 3.4f : reach);
        PathPoly? best = null;
        var bestScore = float.NegativeInfinity;
        var posts = NearbyPosts(uid, here);
        brain.RejectedFlanks.RemoveAll(lane => lane.Until <= now);
        foreach (var (poly, cost) in floor)
        {
            var point = _xform.ToMapCoordinates(poly.Coordinates);
            var offset = point.Position - threat.Position;
            // Once an approach fails, only adjust locally before breaking contact.
            if (adjustFrom is {} origin && (cost > 6f || origin.InRange(point, 1.5f) || !origin.InRange(point, 2.5f)))
                continue;
            var gap = offset.Length();
            if (!cautious && Vector2.DistanceSquared(here.Position, poly.Coordinates.Position) < 1.2f ||
                cautious && (offset.LengthSquared() is < 8f or > 22f || !GoodApproach(brain, offset)) ||
                gap < 0.65f ||
                poly.Box.Width < 0.45f || poly.Box.Height < 0.45f)
                continue;
            var bearing = Bearing(offset);
            var watched = Vector2.Dot(brain.LastSeenFacing, bearing) > 0.55f;
            if (!cautious && watched && Vector2.Dot(brain.LastAttackBearing, bearing) > 0.55f)
                continue;
            if (brain.RejectedFlanks.Exists(lane => lane.Threat.InRange(threat, 2.5f) &&
                    (lane.Launch.InRange(point, 2f) || Vector2.Dot(lane.Bearing, bearing) > 0.82f)))
                continue;
            var score = -4f * Vector2.Dot(brain.LastSeenFacing, bearing)
                - 3f * Vector2.Dot(brain.LastAttackBearing, bearing)
                - 12f * MathF.Max(0, Vector2.Dot(brain.PreviousAttackBearing, bearing) - 0.4f) - 0.58f * cost
                - Crowding(posts, poly.Coordinates.Position);
            if (!cautious)
                score -= 2f * MathF.Max(0, gap - strikeRange) + (watched ? 3f : 0f);
            if (score <= bestScore)
                continue;
            var lane = _interaction.InRangeUnobstructed(point, threat, cautious ? 5f : strikeRange + sprint,
                predicate: e => e == uid || e == target);
            if (!lane)
            {
                // An intermediate corner can advance the fight even if it offers no shot yet.
                if (cautious || gap + 1f >= Vector2.Distance(here.Position, enemy) ||
                    Vector2.Distance(here.Position, poly.Coordinates.Position) < 1.5f)
                    continue;
                score -= 5f;
                if (score <= bestScore) continue;
            }
            best = poly;
            bestScore = score;
        }
        if (best == null)
            return false;

        // Follow short stretches of the chosen graph route. Giving native steering only the
        // final attack tile would let its shortest path cut straight back past the marine.
        var path = new Stack<EntityCoordinates>();
        for (var node = best; parents.TryGetValue(node, out var parent); node = parent)
            path.Push(node.Coordinates);
        var anchor = here.Position;
        var paired = TryComp<CMUCasteCoordinationComponent>(uid, out var group) &&
                     group.Strike is { Broken: false } strike && HasBackup(uid, strike)
            ? _xform.GetMoverCoordinates(strike.Partner(uid)).Position : (Vector2?) null;
        while (path.TryPop(out var point))
        {
            if (paired is {} ally && Vector2.DistanceSquared(point.Position, ally) > 3.5f * 3.5f &&
                Vector2.DistanceSquared(point.Position, enemy) > Vector2.DistanceSquared(here.Position, enemy))
            {
                brain.FlankRoute.Clear();
                return false;
            }
            if (Vector2.DistanceSquared(anchor, point.Position) < 4f)
                continue;
            brain.FlankRoute.Enqueue(point);
            anchor = point.Position;
        }
        brain.FlankDestination = best.Coordinates;
        brain.AdjustedFlank = adjustFrom.HasValue;
        brain.BestWaypointDistance = float.PositiveInfinity;
        brain.ProgressDeadline = now + TimeSpan.FromSeconds(1.25);
        brain.ExposedSince = null;
        brain.Decision = RunnerDecision.Flanking;
        brain.ReassessAt = now + TimeSpan.FromSeconds(6);
        Move(uid, brain.FlankRoute.TryPeek(out var first) ? first : best.Coordinates, 0.35f);
        return true;
    }
}
