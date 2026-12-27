using System.Linq;
using System.Numerics;
using Content.Server.NPC.Components;
using Content.Server.NPC.Pathfinding;
using Content.Shared.NPC;
using Content.Shared.Movement.Components;
using Content.Shared._RMC14.Slow;
using Content.Shared.Physics;
using Content.Shared.Damage.Components;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    private static void ClearManeuver(CMURunnerCombatComponent brain)
    {
        brain.FlankRoute.Clear();
        brain.ExposedSince = null;
        brain.FlankDestination = null;
        brain.EscapePoint = null;
        brain.DodgePoints.Clear();
        brain.NextExitStep = default;
        brain.DestinationHasCover = false;
    }

    private float ExposedExitTime(CMURunnerCombatComponent brain, MapCoordinates here, MapCoordinates threat, float speed)
    {
        if (brain.EscapePoint is not {} end || !brain.DestinationHasCover)
            return float.PositiveInfinity;
        var distance = 0f;
        using var waypoints = brain.DodgePoints.GetEnumerator();
        while (true)
        {
            var hasTurn = waypoints.MoveNext();
            var waypoint = hasTurn ? waypoints.Current : end;
            var there = _xform.ToMapCoordinates(waypoint);
            var leg = there.Position - here.Position;
            var length = leg.Length();
            var steps = (int)MathF.Ceiling(length / 0.5f);
            for (var i = 1; i <= steps; i++)
            {
                distance += length / steps;
                if (distance >= speed || CoverFromThreats(brain, threat, here.Offset(leg * ((float)i / steps))) == 3)
                    return distance / speed;
            }
            if (!hasTurn) return distance / speed;
            here = there;
        }
    }

    private void BeginManeuver(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target, TimeSpan now, bool counterExit = false)
    {
        if (brain.EscapePoint == null || counterExit || brain.TookHit)
            brain.RetreatUntil = now + brain.BreakContactTime;
        ClearManeuver(brain);
        var here = _xform.GetMoverCoordinates(uid);
        var regroup = now < brain.RegroupUntil;
        var pursued = !regroup && (counterExit || now < brain.PursuitUntil) && brain.LastSeen != null;
        var threat = (pursued || regroup) && brain.LastSeen is {} lastSeen ? _xform.ToMapCoordinates(lastSeen) : _xform.GetMapCoordinates(target);
        var enemy = _xform.ToCoordinates(here.EntityId, threat).Position;
        var separationAtStart = Vector2.Distance(enemy, here.Position);
        // The live pursuer is moving into the spot where it last saw us. A nearby
        // recess is worthless if that next sightline immediately reopens the shot.
        var firingLanes = regroup && TryComp<CMUCasteCoordinationComponent>(uid, out var group) &&
            group.NextBreak > now && group.FiringLanes.Count >= 3 ? group.FiringLanes : null;
        var pursuedExit = regroup && brain.BrokePair;
        var urgent = regroup && brain.SurvivalSeconds is > 0 and < 1.6f &&
            (brain.BrokePair || TryComp<CMUCasteCombatComponent>(uid, out var kit) && now < kit.BlastAt);
        var exitHeading = pursuedExit && brain.Disengaging ? _physics.GetMapLinearVelocity(uid) : Vector2.Zero;
        var keepMoving = exitHeading.LengthSquared() > 1;
        var origin = _xform.ToMapCoordinates(here);
        var advance = _xform.ToMapCoordinates(here).Position - threat.Position;
        var nextSight = threat.Offset(advance * MathF.Min(0.85f, 3f / MathF.Max(0.1f, separationAtStart)));
        if (pursued)
        {
            brain.Decision = RunnerDecision.BreakingPursuit;
            brain.PursuitAtDeparture = brain.PursuitUntil;
            brain.VacatedCover = here;
            brain.AvoidCoverUntil = now + TimeSpan.FromSeconds(5);
            brain.TookHit = false;
        }
        var (layer, mask) = _physics.GetHardCollision(uid);
        var parents = brain.SupportingMarine != null || regroup ? new Dictionary<PathPoly, PathPoly>() : null;
        var floor = ReachableFloor(here, layer, mask, parents, enemy, threat, MathF.Min(2.2f, separationAtStart), brain);
        // Trapped next to a chaser, the first step through a door can briefly
        // reduce separation. Allow that step without routing through the chaser.
        if (brain.Disengaging && !floor.Keys.Any(p => Vector2.DistanceSquared(p.Box.Center, here.Position) >= 4))
        {
            parents?.Clear();
            floor = ReachableFloor(here, layer, mask, parents, enemy, threat, 0.65f, brain);
        }
        PathPoly? destinationPoly = null;
        var bestScore = float.NegativeInfinity;
        var posts = NearbyPosts(uid, here);
        var shortestCoverCost = float.PositiveInfinity;
        foreach (var (poly, cost) in floor)
        {
            var point = poly.Coordinates;
            var travel = Vector2.Distance(here.Position, point.Position);
            var separation = Vector2.Distance(enemy, point.Position);
            if (poly.Box.Width < 0.45f || poly.Box.Height < 0.45f || separation > (regroup ? 16f : 11f))
                continue;
            if (brain.VacatedCover is {} vacated && now < brain.AvoidCoverUntil &&
                _xform.ToMapCoordinates(vacated).InRange(_xform.ToMapCoordinates(point), 2.75f))
                continue;
            if (pursued && travel < (brain.SupportingMarine != null ? 1.2f : 3f))
                continue;

            var world = _xform.ToMapCoordinates(point);
            // Compare reachable shelter by walking distance. A partially exposed shoulder
            // can justify another half tile, but never a long dash across the room.
            if (separation > 1f && (!pursued || separation >= MathF.Min(8f, separationAtStart + (brain.SupportingMarine != null ? 0.4f : 2.5f))) && (regroup || cost < shortestCoverCost))
            {
                var protection = CoverFromThreats(brain, threat, world);
                var coverCost = cost + (3 - protection) * (brain.SupportingMarine != null ? 2f : 0.25f);
                if (regroup)
                {
                    var safeGap = brain.SupportingMarine == null ? separation :
                        MathF.Min(separation, (world.Position - brain.SupportPosition.Position).Length());
                    // Break the firing lane first. Extend the escape under cover from there.
                    coverCost += MathF.Max(0, 3 - safeGap) + MathF.Max(0, 1 - travel);
                    if (pursuedExit && protection == 3)
                    {
                        if (CoverAt(nextSight, world) < 3) coverCost += 3;
                        coverCost -= 0.55f * MathF.Min(6, safeGap);
                        if (keepMoving)
                        {
                            // The pursuer is following our previous position. A
                            // slightly closer corner back along that route can
                            // put us directly in its path as we turn around.
                            var direction = Bearing(world.Position - origin.Position);
                            var reverse = -Vector2.Dot(direction, Bearing(exitHeading));
                            coverCost += MathF.Max(0, reverse) * 5;
                            if (safeGap < separationAtStart)
                                coverCost += (separationAtStart - safeGap) * 1.5f;
                            if (brain.Refuge == point)
                                coverCost -= 3;
                            if (coverCost < shortestCoverCost &&
                                _examine.InRangeUnOccluded(nextSight, world, 12, null))
                                coverCost += 2;
                        }
                    }
                }
                // With less than a short sprint left, rank a clear run by
                // actual distance. Tile-edge turns and the extra dodge can
                // otherwise spend the final fraction of a second in sight.
                if (urgent && protection == 3 && travel > 0.5f && travel <= 6 &&
                    _steering.CanMoveStraightTo(uid, world))
                    coverCost = travel + MathF.Max(0, 2.5f - separation);
                if (!urgent && protection >= 3) coverCost += Crowding(posts, point.Position) * .5f;
                if (firingLanes != null && protection >= 3 && coverCost < shortestCoverCost)
                {
                    foreach (var gun in firingLanes)
                        if (CoverAt(gun, world) < 3) coverCost += 3;
                }
                if (protection >= (brain.UnderPressure ? 3 : 1) && coverCost < shortestCoverCost)
                {
                    shortestCoverCost = coverCost;
                    destinationPoly = poly;
                    brain.EscapePoint = point;
                    brain.DestinationHasCover = true;
                }
            }
            if (brain.DestinationHasCover || travel < 2.25f || separation < 2.75f)
                continue;

            var score = -MathF.Abs(separation - (pursued ? 8f : 6f)) - 0.35f * cost;
            if (brain.SupportingMarine != null)
            {
                // If neither gun can be fully screened, crossing one firing lane is still preferable to two.
                score += CoverAt(threat, world) + CoverAt(brain.SupportPosition, world);
                if (firingLanes != null)
                {
                    foreach (var gun in firingLanes)
                        score += CoverAt(gun, world);
                }
                score -= MathF.Max(0, 3 - Vector2.Distance(world.Position, brain.SupportPosition.Position));
            }
            if (brain.PreviousRetreat is {} previous && previous.EntityId == point.EntityId)
                score -= MathF.Max(0, 3f - Vector2.Distance(previous.Position, point.Position));
            score += _random.NextFloat(0f, 1.5f);
            if (score <= bestScore)
                continue;

            bestScore = score;
            destinationPoly = poly;
            brain.EscapePoint = point;
            brain.DestinationHasCover = false;
        }

        if (brain.EscapePoint is not {} end)
        {
            FinishManeuver(uid, brain, now, false);
            brain.NextThink = brain.ReassessAt = now + TimeSpan.FromSeconds(0.15);
            return;
        }

        brain.PreviousRetreat = end;
        var directExit = urgent && brain.DestinationHasCover && _steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(end));
        if (!directExit && parents != null && destinationPoly != null)
        {
            // Retain the turns in the low-exposure route selected by the search.
            var turns = new Stack<EntityCoordinates>();
            var child = destinationPoly;
            var outgoing = Vector2.Zero;
            while (parents.TryGetValue(child, out var parent))
            {
                var direction = Bearing(child.Coordinates.Position - parent.Coordinates.Position);
                if (outgoing != Vector2.Zero && Vector2.Dot(direction, outgoing) < 0.93f)
                    turns.Push(child.Coordinates);
                outgoing = direction;
                child = parent;
            }
            // A long first leg straight away from a pursuer is easy to track. Preserve every
            // required turn, and only bend an exposed stretch if both halves are walkable.
            if (brain.UnderPressure && (brain.BrokePair || now < brain.PursuitUntil))
            {
                var first = end;
                foreach (var turn in turns)
                {
                    if (Vector2.DistanceSquared(here.Position, turn.Position) <= 0.4f) continue;
                    first = turn;
                    break;
                }
                BendPursuitExit(uid, brain, here, first, threat, floor.Keys, mask, target);
            }
            foreach (var bend in turns)
                if (Vector2.DistanceSquared(here.Position, bend.Position) > 0.4f)
                    brain.DodgePoints.Enqueue(bend);
        }
        else if (!brain.DestinationHasCover && !pursued)
            AddDodges(brain, here, end, enemy, floor.Keys, mask, uid, target);
        brain.ReassessAt = now + TimeSpan.FromSeconds(4);
        brain.RetreatProgress = _xform.ToMapCoordinates(here);
        brain.ProgressDeadline = now + TimeSpan.FromSeconds(0.9);
        var goal = brain.DodgePoints.TryPeek(out var dodge) ? dodge : end;
        if (!pursuedExit || !brain.Disengaging ||
            !StepAcrossPursuit(uid, brain, goal, origin, _xform.ToMapCoordinates(goal), now))
            Move(uid, goal, 0.22f);
    }

    private void BendPursuitExit(EntityUid uid, CMURunnerCombatComponent brain, EntityCoordinates here,
        EntityCoordinates end, MapCoordinates threat, IEnumerable<PathPoly> floor, int mask, EntityUid target)
    {
        var delta = end.Position - here.Position;
        var length = delta.Length();
        if (length < 2.8f) return;
        var forward = delta / length;
        var hereWorld = _xform.ToMapCoordinates(here);
        if (CoverFromThreats(brain, threat, hereWorld) == 3) return;
        var destination = _xform.ToMapCoordinates(end);
        var best = float.NegativeInfinity;
        EntityCoordinates? next = null;
        foreach (var poly in floor)
        {
            var leg = poly.Coordinates.Position - here.Position;
            var along = Vector2.Dot(forward, leg);
            if (along < 1 || along > MathF.Min(length - 1, 2.75f)) continue;
            var side = leg - forward * along;
            var detour = leg.Length() + (delta - leg).Length() - length;
            if (side.LengthSquared() < 0.49f || detour > 0.55f) continue;
            var world = _xform.ToMapCoordinates(poly.Coordinates);
            var score = CoverFromThreats(brain, threat, world) - detour -
                Vector2.Dot(brain.LastSidestep, Bearing(world.Position - hereWorld.Position));
            if (score <= best || !_steering.CanMoveStraightTo(uid, world) ||
                !_interaction.InRangeUnobstructed(world, destination, 0, (CollisionGroup)mask, e => e == uid || e == target))
                continue;
            best = score;
            next = poly.Coordinates;
        }
        if (next is not {} bend) return;
        brain.DodgePoints.Enqueue(bend);
        brain.LastSidestep = Bearing(_xform.ToMapCoordinates(bend).Position - hereWorld.Position);
    }

    // Only search connected floor the Runner can cross now. A wall across the corridor
    // can shield a destination, but it cannot also serve as the route to it.
    private Dictionary<PathPoly, float> ReachableFloor(EntityCoordinates here, int layer, int mask,
        Dictionary<PathPoly, PathPoly>? parents = null, Vector2 enemy = default, MapCoordinates threat = default, float clearance = 3.4f, CMURunnerCombatComponent? retreat = null)
    {
        var costs = new Dictionary<PathPoly, float>();
        if (_path.GetPoly(here) is not {} start)
            return costs;

        // The escape planner and the native steering path must agree on
        // which side of a lava pool is reachable.
        var blocked = PathfindingBreadcrumbFlag.Space | PathfindingBreadcrumbFlag.Climb;
        if (HasComp<Content.Server.CMU14.Xenomorphs.Packs.CMUPackTerrainComponent>(here.EntityId))
            blocked |= PathfindingBreadcrumbFlag.Hazard;
        var exposure = parents == null ? null : new Dictionary<PathPoly, int>();
        var frontier = new PriorityQueue<PathPoly, float>();
        frontier.Enqueue(start, 0);
        costs[start] = 0;
        while (frontier.TryDequeue(out var poly, out var cost) && costs.Count < (parents == null ? 240 : 640))
        {
            if (cost > costs[poly])
                continue;
            foreach (var next in poly.Neighbors)
            {
                if (next.GraphUid != here.EntityId || !next.IsValid() ||
                    (next.Data.Flags & blocked) != 0 ||
                    (next.Data.CollisionLayer & mask) != 0 || (next.Data.CollisionMask & layer) != 0)
                    continue;

                var step = Vector2.Distance(poly.Box.Center, next.Box.Center);
                var distance = cost + step;
                if (parents != null)
                {
                    // A route to the far side cannot use the marine's own tile as a shortcut.
                    var range = Vector2.Distance(next.Box.Center, enemy);
                    if (range < clearance && range <= Vector2.Distance(poly.Box.Center, enemy) + 0.01f)
                        continue;
                    if (!exposure!.TryGetValue(next, out var firingLanes))
                    {
                        var point = _xform.ToMapCoordinates(next.Coordinates);
                        firingLanes = retreat == null
                            ? (HasBallisticCover(threat, point) ? 0 : 1)
                            : (CoverAt(threat, point) == 3 ? 0 : 1);
                        if (retreat?.SupportingMarine != null && CoverAt(retreat.SupportPosition, point) < 3)
                            firingLanes++;
                        exposure[next] = firingLanes;
                    }
                    distance += step * firingLanes;
                    distance += MathF.Max(0, clearance + 1.6f - range) * 0.6f;
                }
                if (distance > (parents == null ? 10f : 30f) || costs.TryGetValue(next, out var old) && distance >= old)
                    continue;
                costs[next] = distance;
                if (parents != null) parents[next] = poly;
                frontier.Enqueue(next, distance);
            }
        }
        return costs;
    }

    // Sample the center and both shoulders. Only anchored bullet blockers count as cover.
    public int CoverAt(MapCoordinates threat, MapCoordinates point, float shoulderWidth = 0.32f)
    {
        if (!HasBallisticCover(threat, point))
            return 0;
        var direction = Vector2.Normalize(point.Position - threat.Position);
        var shoulder = new Vector2(-direction.Y, direction.X) * shoulderWidth;
        return 1 + (HasBallisticCover(threat, point.Offset(shoulder)) ? 1 : 0) + (HasBallisticCover(threat, point.Offset(-shoulder)) ? 1 : 0);
    }

    private bool HasBallisticCover(MapCoordinates threat, MapCoordinates point) =>
        !_interaction.InRangeUnobstructed(threat, point, 0, CollisionGroup.BulletImpassable, IgnoreForCover);

    // Glassless frames and other target-only fixtures let a shot aimed at the Runner pass.
    private bool IgnoreForCover(EntityUid entity) => !Transform(entity).Anchored ||
        TryComp<RequireProjectileTargetComponent>(entity, out var targeted) && targeted.Active;

    private void TryAdjustCover(EntityUid uid, CMURunnerCombatComponent brain, MapCoordinates threat, TimeSpan now)
    {
        brain.NextAdjustment = now + TimeSpan.FromSeconds(0.5);
        var here = _xform.GetMoverCoordinates(uid);
        var floor = _path.GetPoly(here);
        if (floor == null || !floor.IsValid())
            return;

        // Stay in the same convex walkable polygon. Each polygon lies within one grid tile.
        var bestDistance = 0.75f * 0.75f;
        EntityCoordinates? best = null;
        for (var x = -2; x <= 2; x++)
        for (var y = -2; y <= 2; y++)
        {
            var step = new Vector2(x, y) * 0.24f;
            var distance = step.LengthSquared();
            var point = here.Offset(step);
            if (distance == 0 || distance >= bestDistance || !floor.Box.Contains(point.Position) ||
                CoverAt(threat, _xform.ToMapCoordinates(point), 0.38f) != 3 ||
                CoverAt(threat, _xform.ToMapCoordinates(here.Offset(step * 0.5f))) == 0 ||
                !_steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(point)))
                continue;
            best = point;
            bestDistance = distance;
        }
        if (best is not {} goal)
            return;
        brain.Decision = RunnerDecision.AdjustingCover;
        brain.EscapePoint = goal;
        brain.DestinationHasCover = true;
        brain.AdjustmentDeadline = now + TimeSpan.FromSeconds(0.55);
        _speed.RefreshMovementSpeedModifiers(uid);
        Move(uid, goal, 0.04f);
    }

    private void AdvanceAdjustment(EntityUid uid, CMURunnerCombatComponent brain, TimeSpan now)
    {
        var here = _xform.GetMapCoordinates(uid);
        if (brain.Target is {} target && !TerminatingOrDeleted(target) && !brain.TookHit &&
            now < brain.AdjustmentDeadline && now < brain.ReassessAt && brain.EscapePoint is {} end &&
            TryComp<NPCSteeringComponent>(uid, out var steer) && steer.Status == SteeringStatus.Moving)
        {
            var threat = _xform.GetMapCoordinates(target);
            var protection = CoverFromThreats(brain, threat, here);
            if (protection is 1 or 2 && !here.InRange(_xform.ToMapCoordinates(end), 0.08f) &&
                CoverAt(threat, _xform.ToMapCoordinates(end)) == 3)
                return;
        }

        ClearManeuver(brain);
        _steering.Unregister(uid);
        brain.Decision = RunnerDecision.HoldingCover;
        brain.NextThink = now;
        brain.NextAdjustment = now + TimeSpan.FromSeconds(0.4);
        _speed.RefreshMovementSpeedModifiers(uid);
    }

    private void AddDodges(CMURunnerCombatComponent brain, EntityCoordinates here, EntityCoordinates end,
        Vector2 enemy, IEnumerable<PathPoly> floor, int mask, EntityUid uid, EntityUid target)
    {
        var delta = end.Position - here.Position;
        var length = delta.Length();
        var forward = delta / length;
        var side = new Vector2(-forward.Y, forward.X);
        var sign = _random.Next(2) == 0 ? 1 : -1;
        var from = here;
        var count = length >= 4.25f ? 2 : 1;
        for (var i = 1; i <= count; i++)
        {
            var along = length * i / (count + 1);
            EntityCoordinates? best = null;
            var bestError = float.PositiveInfinity;
            foreach (var poly in floor)
            {
                var point = poly.Coordinates;
                var offset = point.Position - here.Position;
                var progress = Vector2.Dot(offset, forward);
                var lateral = Vector2.Dot(offset, side);
                if (MathF.Abs(progress - along) > 0.85f || progress < 0.55f || progress > length - 0.65f ||
                    MathF.Abs(lateral) < 0.85f || MathF.Abs(lateral) > 2.5f ||
                    Vector2.DistanceSquared(point.Position, enemy) < 2.25f)
                    continue;
                var error = MathF.Abs(progress - along) + MathF.Abs(MathF.Abs(lateral) - 1.65f);
                if (lateral * sign < 0)
                {
                    if (brain.DodgePoints.Count > 0) continue;
                    error += 1.5f;
                }
                if (error >= bestError || !_interaction.InRangeUnobstructed(_xform.ToMapCoordinates(from),
                    _xform.ToMapCoordinates(point), 0, (CollisionGroup) mask, e => e == uid || e == target))
                    continue;
                best = point;
                bestError = error;
            }
            if (best is not {} dodge)
                continue;
            brain.DodgePoints.Enqueue(dodge);
            from = dodge;
            sign = Vector2.Dot(dodge.Position - here.Position, side) > 0 ? -1 : 1;
        }
    }

    // Keep the escape route, but vary the next step if the pursuer can
    // track us straight down a corridor. Recheck against the last sighting
    // and actual velocity each time, including after a turn in the route.
    private bool StepAcrossPursuit(EntityUid uid, CMURunnerCombatComponent brain, EntityCoordinates goal,
        MapCoordinates here, MapCoordinates waypoint, TimeSpan now)
    {
        if (brain.LastSeen is not {} last || now - brain.SeenAt > TimeSpan.FromSeconds(0.35))
            return false;
        var threat = _xform.ToMapCoordinates(last);
        var leg = waypoint.Position - here.Position;
        var distance = leg.Length();
        if (distance < 0.95f || CoverAt(threat, here) == 3)
            return false;
        if (brain.BrokePair && brain.Disengaging)
            return StrideToShelter(uid, brain, threat, here, goal, waypoint, leg / distance, distance, now);
        if (distance < 1.45f) return false;
        if (brain.DestinationHasCover && brain.SurvivalSeconds is > 0 and < 1.6f &&
            brain.DodgePoints.Count == 0 && _steering.CanMoveStraightTo(uid, waypoint))
            return false;
        var forward = leg / distance;
        var line = Bearing(here.Position - threat.Position);
        var stride = Math.Clamp(Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed * 0.22f, 0.75f, 1.45f);
        if (Vector2.Dot(forward, line) < 0.55f ||
            CoverAt(threat, here.Offset(forward * stride)) == 3)
            return false;
        var lateral = new Vector2(-forward.Y, forward.X);
        var momentum = _physics.GetMapLinearVelocity(uid) * 0.2f;
        var (_, mask) = _physics.GetHardCollision(uid);
        EntityCoordinates? best = null;
        var value = 0.3f;
        for (var sign = -1; sign <= 1; sign += 2)
        {
            var step = (forward * 0.81f + lateral * (0.58f * sign)) * stride;
            var point = here.Offset(step);
            // Never turn back, and never need a new path just to finish this leg.
            var protection = CoverAt(threat, point);
            if (Vector2.Distance(point.Position, waypoint.Position) > distance - 0.5f * stride ||
                protection < 3 && Vector2.Dot(step, line) < 0.1f)
                continue;
            var change = step - momentum;
            var across = (change - line * Vector2.Dot(line, change)).Length();
            var score = across + protection;
            if (score <= value || !_steering.CanMoveStraightTo(uid, point) ||
                !_interaction.InRangeUnobstructed(point, waypoint, 0, (CollisionGroup)mask, e => e == uid))
                continue;
            var destination = _xform.ToCoordinates(goal.EntityId, point);
            if (_path.GetPoly(destination) is not {} floor || !floor.IsValid())
                continue;
            best = destination;
            value = score;
        }
        if (best is not {} next)
            return false;
        brain.NextExitStep = now + TimeSpan.FromSeconds(0.18);
        Move(uid, next, 0.1f, immediate: true);
        return true;
    }

    // Preserve the route around obstacles, but don't run straight away
    // from the last marine for the entire exposed part of a leg.
    private bool StrideToShelter(EntityUid uid, CMURunnerCombatComponent brain, MapCoordinates threat,
        MapCoordinates here, EntityCoordinates goal, MapCoordinates waypoint, Vector2 forward, float distance, TimeSpan now)
    {
        var speed = Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed;
        if (speed < 1) return false;
        var seconds = Math.Clamp(0.65f / speed, 0.1f, 0.2f);
        var ticks = Math.Max(1, (int)Math.Round(seconds / _time.TickPeriod.TotalSeconds));
        var duration = (float)(_time.TickPeriod * ticks).TotalSeconds;
        var stride = MathF.Min(speed * duration, distance - 0.15f);
        if (CoverAt(threat, here.Offset(forward * stride)) == 3)
            return false;

        var motion = _physics.GetMapLinearVelocity(uid);
        var projected = here.Position + motion * duration;
        var line = PursuitLine.Estimate(brain, here, threat.Position, motion, now, speed, duration);
        var side = new Vector2(-forward.Y, forward.X);
        var (_, mask) = _physics.GetHardCollision(uid);
        var best = float.NegativeInfinity;
        EntityCoordinates? next = null;
        for (var i = -4; i <= 4; i++)
        {
            var angle = i * MathF.PI / 12;
            var direction = forward * MathF.Cos(angle) + side * MathF.Sin(angle);
            var step = here.Offset(direction * stride);
            var progress = distance - Vector2.Distance(step.Position, waypoint.Position);
            if (progress < stride * 0.35f || step.InRange(threat, 0.65f))
                continue;
            var protection = CoverAt(threat, step);
            var shift = LateralShift(threat.Position, projected, step.Position - projected);
            // Preserve the turn around cover while breaking the heading
            // the pursuer saw before this stride. A reversal may cross
            // that line midway through an otherwise safe-looking step.
            var middle = (here.Position + step.Position) * 0.5f;
            var risk = CrossingRisk(threat.Position, line.Early, line.Late, middle, step.Position);
            var score = 2.5f * progress + 1.5f * shift + protection - 4 * risk;
            if (score <= best) continue;
            // Aim beyond the step so steering doesn't brake at every change of direction.
            var aim = here.Offset(direction * MathF.Min(distance, stride + 0.38f));
            var destination = _xform.ToCoordinates(goal.EntityId, aim);
            if (_path.GetPoly(destination) is not {} floor || !floor.IsValid() ||
                !_steering.CanMoveStraightTo(uid, aim) ||
                !_interaction.InRangeUnobstructed(step, waypoint, 0, (CollisionGroup)mask, e => e == uid))
                continue;
            next = destination;
            best = score;
        }
        if (next == null) return false;
        brain.NextExitStep = now + _time.TickPeriod * ticks;
        Move(uid, next.Value, 0.1f, immediate: true);
        return true;
    }

    private void AdvanceManeuver(EntityUid uid, CMURunnerCombatComponent brain, TimeSpan now)
    {
        var end = brain.EscapePoint!.Value;
        var here = _xform.GetMapCoordinates(uid);
        var hasDodge = brain.DodgePoints.TryPeek(out var dodge);
        var goal = hasDodge ? dodge : end;
        // A sprinting Runner can orbit a point it cannot turn tightly enough to touch.
        // Stop on sheltered floor as soon as the marine's shot is blocked.
        var targetPoint = _xform.ToMapCoordinates(goal);
        var arrived = here.InRange(targetPoint, 0.75f);
        if (arrived && brain.Decision == RunnerDecision.BreakingPursuit &&
            brain.PursuitUntil > brain.PursuitAtDeparture && now < brain.PursuitUntil &&
            brain.LastSeen is {} seen && here.InRange(_xform.ToMapCoordinates(seen), 4.5f) &&
            brain.Target is {} pursuer && !TerminatingOrDeleted(pursuer))
        {
            BeginManeuver(uid, brain, pursuer, now);
            return;
        }
        if (!hasDodge && brain.DestinationHasCover && brain.Target is {} target && !TerminatingOrDeleted(target))
        {
            var threat = _xform.GetMapCoordinates(target);
            var protection = CoverFromThreats(brain, threat, here);
            var passedPocket = brain.VacatedCover is not {} pocket || now >= brain.AvoidCoverUntil ||
                !here.InRange(_xform.ToMapCoordinates(pocket), 2.75f);
            if (passedPocket && protection >= (brain.UnderPressure ? 3 : 1) && (arrived || brain.Decision != RunnerDecision.BreakingPursuit &&
                    protection == 3 && now >= brain.RegroupUntil && !here.InRange(threat, 1f)) &&
                CoverFromThreats(brain, threat, here.Offset(_physics.GetMapLinearVelocity(uid) * 0.06f)) > 0)
            {
                FinishManeuver(uid, brain, now, true);
                return;
            }
            if (protection == 0 && brain.NextExitStep == default && (here.InRange(targetPoint, 0.35f) ||
                TryComp<NPCSteeringComponent>(uid, out var stopped) && stopped.Status == SteeringStatus.InRange) &&
                CoverFromThreats(brain, threat, targetPoint) == 0)
            {
                // Native steering has arrived but the marine can shoot this tile now.
                // Replan on the next decision instead of waiting for the stuck watchdog.
                brain.VacatedCover = end;
                brain.AvoidCoverUntil = now + TimeSpan.FromSeconds(0.7);
                FinishManeuver(uid, brain, now, false);
                brain.ReassessAt = brain.NextThink = now;
                return;
            }
            if (arrived && brain.Decision == RunnerDecision.BreakingPursuit)
            {
                FinishManeuver(uid, brain, now, false);
                return;
            }
            arrived = false;
        }
        if (now < brain.ReassessAt && HasComp<RMCRootedComponent>(uid))
        {
            // The leap landing briefly immobilizes its attacker. Keep the chosen route through the root.
            _steering.Unregister(uid);
            brain.ProgressDeadline = now + TimeSpan.FromSeconds(0.9);
            return;
        }
        if (!here.InRange(brain.RetreatProgress, 0.4f))
        {
            brain.RetreatProgress = here;
            brain.ProgressDeadline = now + TimeSpan.FromSeconds(0.9);
        }
        if (now >= brain.ProgressDeadline && brain.ProgressDeadline != default)
        {
            FinishManeuver(uid, brain, now, false);
            return;
        }
        if (now < brain.ReassessAt && !TryComp<NPCSteeringComponent>(uid, out _))
        {
            Move(uid, goal, 0.22f);
            return;
        }
        var failed = TryComp<NPCSteeringComponent>(uid, out var steer) && steer.Status == SteeringStatus.NoPath;
        if (now >= brain.ReassessAt || failed && !hasDodge)
        {
            FinishManeuver(uid, brain, now, false);
            return;
        }
        if (!arrived && !failed)
        {
            if (now >= brain.NextExitStep)
            {
                if ((brain.Disengaging && brain.BrokePair || brain.SupportingMarine != null &&
                     TryComp<CMUCasteCombatComponent>(uid, out var kit) && now < kit.BlastAt) &&
                    StepAcrossPursuit(uid, brain, goal, here, targetPoint, now))
                    return;
                if (brain.NextExitStep != default)
                {
                    brain.NextExitStep = default;
                    Move(uid, goal, 0.22f);
                }
            }
            // At sprint speed the normal blend can preserve a tangential bearing for a whole tile.
            // Let the final approach use the current seek direction and obstacle avoidance.
            if (!hasDodge && here.InRange(targetPoint, 1.4f) && steer != null)
                Array.Clear(steer.Interest);
            return;
        }
        if (hasDodge)
        {
            brain.DodgePoints.Dequeue();
            brain.NextExitStep = default;
            Move(uid, brain.DodgePoints.TryPeek(out var next) ? next : end, 0.22f);
            return;
        }
        FinishManeuver(uid, brain, now, true);
    }

    private void FinishManeuver(EntityUid uid, CMURunnerCombatComponent brain, TimeSpan now, bool arrived)
    {
        // A sighting at the old corner cannot justify another retreat from the new one.
        // Fresh movement toward this position can still dislodge the Runner.
        if (brain.Decision == RunnerDecision.BreakingPursuit)
        {
            brain.PursuitUntil = now;
            brain.ClosingTravel = 0;
        }
        var covered = arrived && now >= brain.PursuitUntil && brain.DestinationHasCover && brain.Target is {} target && !TerminatingOrDeleted(target) &&
            CoverFromThreats(brain, _xform.GetMapCoordinates(target), _xform.GetMapCoordinates(uid)) > 0;
        ClearManeuver(brain);
        _steering.Unregister(uid);
        brain.Decision = covered ? RunnerDecision.HoldingCover : RunnerDecision.Recovering;
        brain.NextAdjustment = now + TimeSpan.FromSeconds(0.18);
        brain.ReassessAt = covered ? now + brain.BreakContactTime : now;
        brain.NextThink = now;
        if (covered && brain.ReassessAt < brain.HoldAfterFailedPassUntil)
            brain.ReassessAt = brain.HoldAfterFailedPassUntil;
    }
}
