using System.Numerics;
using Content.Server.NPC.Pathfinding;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared.DoAfter;
using Content.Shared._RMC14.Xenonids.Leap;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    // Body alignment for area attacks and diagnostics. Marine shots ignore teammates.
    public static bool InterceptsLane(Vector2 from, Vector2 to, Vector2 body)
    {
        var delta = to - from;
        var lengthSquared = delta.LengthSquared();
        if (lengthSquared < 0.0001f) return false;
        var t = Vector2.Dot(body - from, delta) / lengthSquared;
        return t is > 0 and < 1 && Vector2.DistanceSquared(from + delta * t, body) <= 0.36f * 0.36f;
    }

    private void ObserveSupport(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target, TimeSpan now)
    {
        if (now >= brain.SupportSeenUntil || brain.SupportingMarine is {} old && (TerminatingOrDeleted(old) || !_mob.IsAlive(old)))
            brain.SupportingMarine = null;
        if (now < brain.NextSupportScan)
        {
            // A nearby partner can cross the lead's shoulder between
            // scans. Refresh only the known, visible contact here.
            if (brain.SupportingMarine is {} known && brain.TackleTarget == target)
            {
                var observer = _xform.GetMapCoordinates(uid);
                var position = _xform.GetMapCoordinates(known);
                if (observer.InRange(position, 5) && _examine.InRangeUnOccluded(observer, position, 5, null))
                    brain.SupportPosition = position;
            }
            return;
        }
        brain.NextSupportScan = now + TimeSpan.FromSeconds(brain.SupportingMarine == null ? 0.5 : 0.15);
        var here = _xform.GetMapCoordinates(uid);
        var best = 10f;
        foreach (var marine in _lookup.GetEntitiesInRange<MarineComponent>(here, best))
        {
            if (marine.Owner == target || !_mob.IsAlive(marine.Owner)) continue;
            var there = _xform.GetMapCoordinates(marine.Owner);
            var gap = (there.Position - here.Position).Length();
            if (gap >= best || !_examine.InRangeUnOccluded(here, there, best, null)) continue;
            best = gap;
            brain.SupportingMarine = marine.Owner;
            brain.SupportPosition = there;
            brain.SupportSeenUntil = now + TimeSpan.FromSeconds(2.5);
        }
    }

    private int CoverFromThreats(CMURunnerCombatComponent brain, MapCoordinates threat, MapCoordinates point)
    {
        var cover = CoverAt(threat, point);
        return cover == 0 || brain.SupportingMarine == null ? cover : Math.Min(cover, CoverAt(brain.SupportPosition, point));
    }

    private bool HandleRangedCover(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, bool visible, TimeSpan now)
    {
        if (brain.Exchange == ExchangeDecision.Finish || brain.EscapePoint != null || brain.LastSeen is not {} seen)
        {
            kit.ReloadCover = kit.PeekPoint = null;
            return false;
        }
        var here = _xform.GetMoverCoordinates(uid);
        var threat = _xform.ToMapCoordinates(seen);
        var world = _xform.ToMapCoordinates(here);
        if (kit.PeekPoint is {} peek)
        {
            if (now < kit.CoverDeadline && !visible && !world.InRange(_xform.ToMapCoordinates(peek), 0.22f))
            {
                Move(uid, peek, 0.15f);
                return true;
            }
            kit.PeekPoint = null;
            kit.FiringUntil = default;
            kit.NextCoverSearch = now + TimeSpan.FromSeconds(0.35);
            StartAttackManeuver(uid, brain, RunnerDecision.HoldingFiringLane);
            if (visible) brain.TookHit = false;
            return false;
        }
        if (kit.ReloadCover is {} shelter)
        {
            if (now >= kit.CoverDeadline || CoverFromThreats(brain, threat, _xform.ToMapCoordinates(shelter)) < 3)
                kit.ReloadCover = null;
            else if (CoverFromThreats(brain, threat, world) < 3 ||
                     !world.InRange(_xform.ToMapCoordinates(shelter), .4f) &&
                     RecoveryRisk(threat, world) > RecoveryRisk(threat, _xform.ToMapCoordinates(shelter)))
            {
                Move(uid, shelter, 0.13f);
                AttackOnExit(uid, brain, target, visible, now);
                return true;
            }
            else
            {
                if (brain.Decision != RunnerDecision.ReloadingBehindCover)
                    StartAttackManeuver(uid, brain, RunnerDecision.ReloadingBehindCover);
                if (now < kit.PeekAfter) return true;
                kit.PeekAfter = now + TimeSpan.FromSeconds(0.35);
                var firingRange = 0f;
                foreach (var (action, range) in kit.Attacks)
                    if (range > Math.Max(3, firingRange) && UsefulAttack(uid, target, action) && ReadyAction(uid, action) != null)
                        firingRange = range;
                if (firingRange == 0) return true;
                if (FindRangedPosition(uid, brain, kit, threat, here, firingRange) is {} firingPoint)
                {
                    kit.PeekPoint = firingPoint;
                    kit.ReloadCover = null;
                    kit.CoverDeadline = now + TimeSpan.FromSeconds(1.4);
                    StartAttackManeuver(uid, brain, RunnerDecision.Peeking);
                    Move(uid, firingPoint, 0.15f);
                    return true;
                }
                // Keep the corner while a second marine covers the only shot.
                if (brain.SupportingMarine != null && now < kit.CoverDeadline)
                    return true;
                kit.ReloadCover = null;
                kit.FiringUntil = default;
                return false;
            }
        }
        if (now < kit.NextCoverSearch || now >= kit.FiringUntil || !visible) return false;
        kit.NextCoverSearch = now + TimeSpan.FromSeconds(0.45);
        if (FindRangedPosition(uid, brain, kit, threat, here, 0) is not {} cover) return false;
        kit.ReloadCover = cover;
        kit.CoverDeadline = now + TimeSpan.FromSeconds(4);
        kit.PeekAfter = now + TimeSpan.FromSeconds(0.65);
        StartAttackManeuver(uid, brain, RunnerDecision.RepositioningAfterShot);
        Move(uid, cover, 0.13f);
        return true;
    }

    private void LeaveRest(EntityUid uid, CMURunnerCombatComponent brain)
    {
        if (HasComp<XenoRestingComponent>(uid))
            TryCasteAction(uid, brain, uid, "ActionXenoRest");
        brain.RestingInCover = HasComp<XenoRestingComponent>(uid);
    }

    private void LeaveSurvivor(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        MapCoordinates threat, MapCoordinates here, bool clear, bool observed, TimeSpan now)
    {
        brain.Exchange = ExchangeDecision.Withdraw;
        brain.TookHit = false;
        brain.RegroupUntil = now + TimeSpan.FromSeconds(0.45);
        if (brain.RestingInCover && !observed && HasComp<XenoRestingComponent>(uid))
        {
            brain.PlanReason = "Recover on weeds while the pursuer is out of sight";
            return;
        }
        if (observed)
        {
            brain.LastExposed = here;
            // A fleeting glimpse through a doorway shouldn't undo the exit
            // route. Keep its destination only while it still breaks sight.
            if (brain.Refuge is {} refuge && (!refuge.IsValid(EntityManager) ||
                CoverAt(threat, _xform.ToMapCoordinates(refuge)) != 3 ||
                _examine.InRangeUnOccluded(threat, _xform.ToMapCoordinates(refuge), 12, null)))
                brain.Refuge = null;
        }
        if (CoverAt(threat, here) == 3)
        {
            if (!clear && now >= brain.NextDig && TryStartTunnel(uid, brain, threat, now))
                return;
            brain.PlanReason = "Leave the last sighting behind";
            if (TryExtendScreenedExit(uid, brain, now)) return;
            if (!clear)
            {
                if (brain.Decision != RunnerDecision.HoldingCover)
                    StartAttackManeuver(uid, brain, RunnerDecision.HoldingCover);
                brain.PlanReason = observed ? "Hold behind the barrier" : "Recover out of the pursuer's sight";
                // A Healer can't salve itself. Rest on weeds only after the
                // escape has stopped, with enough time to get up if spotted.
                if (!observed && now - brain.SeenAt > TimeSpan.FromSeconds(3) &&
                    RecoveryRisk(threat, here) < 8 && _weeds.IsOnFriendlyWeeds(uid) && TryComp<CMUCasteCombatComponent>(uid, out var resting) &&
                    resting.Stance == CasteStance.DefendWeeds)
                {
                    if (!HasComp<XenoRestingComponent>(uid) && TryCasteAction(uid, brain, uid, "ActionXenoRest"))
                        brain.RestingInCover = true;
                    if (brain.RestingInCover)
                        brain.PlanReason = "Recover on weeds while the pursuer is out of sight";
                }
                else if (!observed && now - brain.SeenAt > brain.BreakContactTime &&
                    now >= brain.NextDig &&
                    TryComp<CMUCasteCombatComponent>(uid, out var builder) && builder.Stance == CasteStance.DefendWeeds &&
                    builder.Preparation is {} plant && now >= builder.NextPreparation && !_weeds.IsOnWeeds(uid))
                {
                    builder.NextPreparation = now + TimeSpan.FromSeconds(1);
                    if (TryCasteAction(uid, brain, uid, plant))
                    {
                        builder.WeedAnchor = _xform.GetMoverCoordinates(uid);
                        builder.NextPreparation = now + TimeSpan.FromSeconds(8);
                    }
                }
                return;
            }
        }

        brain.PlanReason = "Break contact with the surviving marine";
        brain.ScreenedExit = null;
        if (brain.EscapePoint == null || now >= brain.NextPositionReview &&
            CoverAt(threat, _xform.ToMapCoordinates(brain.EscapePoint.Value)) < 3)
        {
            brain.NextPositionReview = now + TimeSpan.FromSeconds(0.4);
            brain.Decision = RunnerDecision.EvadingHit;
            BeginManeuver(uid, brain, target, now);
        }
        if (brain.EscapePoint is {} cover && brain.LeapAction == "ActionXenoDash" &&
            ReadyLeap(uid) != null && brain.DestinationHasCover)
        {
            var dash = _xform.ToMapCoordinates(cover);
            if (here.InRange(dash, 6) && !here.InRange(dash, 1.5f) && CoverAt(threat, dash) == 3 &&
                _steering.CanMoveStraightTo(uid, dash) && TryCasteAction(uid, brain, target, "ActionXenoDash", cover))
            {
                brain.PlanReason = "Dash behind cover after the first down";
                brain.NextThink = now + _time.TickPeriod;
                return;
            }
        }
        AttackOnExit(uid, brain, target, clear, now);
    }

    // Once the first corner has blocked the shots, put distance between the xeno and its last sighting.
    // Every sampled point on this short leg must stay screened from both known attackers.
    private bool TryExtendScreenedExit(EntityUid uid, CMURunnerCombatComponent brain, TimeSpan now)
    {
        if (brain.LastSeen is not {} last) return false;
        var here = _xform.GetMoverCoordinates(uid);
        var origin = _xform.ToMapCoordinates(here);
        var threat = _xform.ToMapCoordinates(last);
        if (CoverFromThreats(brain, threat, origin) != 3)
        {
            if (brain.ScreenedExit != null)
            {
                // A chaser rounded the corner mid-stride. The old order no longer leads through shelter.
                brain.ReassessAt = now;
            }
            brain.ScreenedExit = null;
            return false;
        }
        if (brain.ScreenedExit is {} goal)
        {
            var endpoint = _xform.ToMapCoordinates(goal);
            if (now < brain.ScreenedExitDeadline && !origin.InRange(endpoint, 0.32f) &&
                CoverFromThreats(brain, threat, endpoint) == 3 &&
                CoverFromThreats(brain, threat, origin.Offset((endpoint.Position - origin.Position) * 0.5f)) == 3)
            {
                Move(uid, goal, 0.2f);
                return true;
            }
            brain.ScreenedExit = null;
            StartAttackManeuver(uid, brain, RunnerDecision.HoldingCover);
            brain.ReassessAt = now + brain.BreakContactTime;
            if (brain.BrokePair) brain.NextScreenedExit = now;
        }
        if (now < brain.NextScreenedExit) return false;
        brain.NextScreenedExit = now + TimeSpan.FromSeconds(0.7);
        float Gap(MapCoordinates position)
        {
            var primary = (position.Position - threat.Position).Length();
            return brain.SupportingMarine == null ? primary : Math.Min(primary, (position.Position - brain.SupportPosition.Position).Length());
        }
        var startGap = Gap(origin);
        var startRisk = RecoveryRisk(threat, origin);
        if (brain.Disengaging && brain.LastExposed is {} sighting)
        {
            var separation = Vector2.Distance(origin.Position, sighting.Position);
            if (now - brain.SeenAt > TimeSpan.FromSeconds(1.5) &&
                separation >= 5 && OpenApproaches(origin) <= 2 && CoverAt(sighting, origin) == 3 &&
                !_examine.InRangeUnOccluded(sighting, origin, 12, null))
                return false;
            if (now - brain.SeenAt > TimeSpan.FromSeconds(6)) return false;
        }
        else if (startGap >= (brain.BrokePair ? 12 : 8) || now - brain.SeenAt > TimeSpan.FromSeconds(4)) return false;
        var (layer, mask) = _physics.GetHardCollision(uid);
        // Once the partner is alone, route past a second bend. A straight leg often
        // ends in a doorway where the next step of the chase opens the lane again.
        if (brain.BrokePair && EscapeAroundBend(uid, brain, here, threat, layer, mask, now))
            return true;
        var best = 0.6f;
        var nearby = ReachableFloor(here, layer, mask);
        var enemy = _xform.ToCoordinates(here.EntityId, threat).Position;
        foreach (var (poly, cost) in nearby)
        {
            if (cost is < 1.5f or > 5 || poly.Box.Width < 0.45f || poly.Box.Height < 0.45f) continue;
            var point = _xform.ToMapCoordinates(poly.Coordinates);
            var benefit = Gap(point) - startGap - cost * 0.18f;
            if (startRisk > 0) benefit += (startRisk - RecoveryRisk(threat, point)) * .4f;
            if (benefit <= best || CoverFromThreats(brain, threat, point) != 3 || !_steering.CanMoveStraightTo(uid, point)) continue;
            var delta = point.Position - origin.Position;
            var steps = (int) Math.Ceiling(delta.Length() / 0.45f);
            var screened = true;
            for (var i = 1; i < steps; i++)
            {
                if (CoverFromThreats(brain, threat, origin.Offset(delta * ((float) i / steps))) == 3) continue;
                screened = false;
                break;
            }
            if (!screened || brain.Disengaging && brain.BrokePair && !HasWayOut(poly, nearby, enemy)) continue;
            best = benefit;
            brain.ScreenedExit = poly.Coordinates;
        }
        if (brain.ScreenedExit is not {} next) return false;
        StartAttackManeuver(uid, brain, RunnerDecision.MovingBehindCover);
        brain.ScreenedExitDeadline = now + TimeSpan.FromSeconds(2);
        Move(uid, next, 0.2f);
        return true;
    }

    // Sample long sightlines, including those through panes. A distant endpoint
    // in a wide corridor is easy to rediscover from several different approaches.
    private int OpenApproaches(MapCoordinates point)
    {
        var open = 0;
        for (var i = 0; i < 12; i++)
        {
            var angle = i * MathF.Tau / 12;
            var edge = point.Offset(new Vector2(MathF.Cos(angle), MathF.Sin(angle)) * 5);
            if (_examine.InRangeUnOccluded(point, edge, 6, null))
                open++;
        }
        return open;
    }

    private bool EscapeAroundBend(EntityUid uid, CMURunnerCombatComponent brain, EntityCoordinates here,
        MapCoordinates threat, int layer, int mask, TimeSpan now)
    {
        var origin = _xform.ToMapCoordinates(here);
        var distance = Vector2.Distance(origin.Position, threat.Position);
        var approach = origin.Position - threat.Position;
        var turn = threat.Offset(approach * 0.8f);
        var midway = threat.Offset(approach * 0.5f);
        var heading = Bearing(approach);
        var side = new Vector2(-heading.Y, heading.X);
        var parents = new Dictionary<PathPoly, PathPoly>();
        var enemy = _xform.ToCoordinates(here.EntityId, threat).Position;
        var floor = ReachableFloor(here, layer, mask, parents, enemy, threat, MathF.Min(distance, 2), brain);
        var score = 0.75f;
        EntityCoordinates? next = null;
        EntityCoordinates? refuge = null;
        foreach (var (poly, cost) in floor)
        {
            if (cost < 2 || cost > (brain.Disengaging ? 14 : 10) || poly.Box.Width < 0.45f || poly.Box.Height < 0.45f) continue;
            var goal = _xform.ToMapCoordinates(poly.Coordinates);
            var gain = Vector2.Distance(threat.Position, goal.Position) - distance;
            var crossing = brain.Disengaging && distance > 4;
            var minimumGain = crossing ? -MathF.Min(3.5f, distance - 3) : distance > 5 ? -1.5f : 0.6f;
            if (gain <= minimumGain ||
                !brain.Disengaging && gain + 7 - cost * 0.35f <= score || CoverAt(threat, goal) != 3 ||
                CoverAt(turn, goal) != 3) continue;
            // Favour side passages that stay hidden along the chaser's approach.
            var lateral = MathF.Abs(Vector2.Dot(goal.Position - origin.Position, side));
            var value = MathF.Min(gain, 3) - cost * 0.35f + (CoverAt(origin, goal) == 3 ? 3 : 0) +
                MathF.Min(2, lateral * 0.6f) + (CoverAt(midway, goal) == 3 ? 1 : -2);
            if (brain.Disengaging && brain.LastExposed is {} exposed)
            {
                // The chaser can follow the last sighting even after the first lane closes.
                // Prefer a second room which can't be seen from that tile, including through glass.
                var depth = Vector2.Distance(exposed.Position, goal.Position);
                value += MathF.Min(7, depth) * 0.6f;
                if (CoverAt(exposed, goal) == 3 && !_examine.InRangeUnOccluded(exposed, goal, 12, null))
                    value += 5;
                if (brain.Refuge == poly.Coordinates) value += 5;
                if (value <= score) continue;
                value -= OpenApproaches(goal) * 1.3f;
                // A small room can look ideal until the pursuer reaches
                // its only door. While tracked, prefer shelter with an
                // onward route, even if it isn't quite as secluded.
                if (value > score && now - brain.SeenAt < TimeSpan.FromSeconds(2) &&
                    !HasWayOut(poly, floor, enemy))
                    value -= 6;
            }
            if (value <= score) continue;
            // Follow the furthest visible waypoint whose entire shortcut is still safe.
            // Re-evaluate the rest after the turn instead of blindly following a stale path.
            var node = poly;
            while (parents.TryGetValue(node, out var parent))
            {
                var point = _xform.ToMapCoordinates(node.Coordinates);
                var leg = point.Position - origin.Position;
                if (leg.LengthSquared() < 0.6f) break;
                if (Vector2.Distance(threat.Position, point.Position) >= distance - (crossing ? 1.5f : 0.25f) &&
                    _steering.CanMoveStraightTo(uid, point) && ScreenedLeg(origin, threat, leg))
                {
                    next = node.Coordinates;
                    refuge = poly.Coordinates;
                    score = value;
                    break;
                }
                node = parent;
            }
        }
        if (next is not {} step) return false;
        if (brain.Disengaging) brain.Refuge = refuge;
        StartAttackManeuver(uid, brain, RunnerDecision.MovingBehindCover);
        brain.PlanReason = "Break pursuit around another corner";
        brain.ScreenedExit = step;
        brain.ScreenedExitDeadline = now + TimeSpan.FromSeconds(2);
        Move(uid, step, 0.2f);
        return true;
    }

    // Search the same validated floor as the escape route. A second
    // passage counts only if we can get a few tiles clear without
    // backtracking into the pursuer's approach.
    private static bool HasWayOut(PathPoly shelter, Dictionary<PathPoly, float> floor, Vector2 threat)
    {
        var start = shelter.Box.Center;
        var away = Bearing(start - threat);
        var visited = new HashSet<PathPoly> { shelter };
        var queue = new Queue<PathPoly>();
        queue.Enqueue(shelter);
        while (queue.TryDequeue(out var current) && visited.Count < 64)
        {
            foreach (var next in current.Neighbors)
            {
                if (!floor.ContainsKey(next) || !visited.Add(next)) continue;
                var offset = next.Box.Center - start;
                if (Vector2.Dot(offset, away) < -0.65f) continue;
                if (offset.LengthSquared() >= 9) return true;
                queue.Enqueue(next);
            }
        }
        return false;
    }

    private bool ScreenedLeg(MapCoordinates from, MapCoordinates threat, Vector2 leg)
    {
        var steps = (int)MathF.Ceiling(leg.Length() / 0.45f);
        for (var i = 1; i <= steps; i++)
            if (CoverAt(threat, from.Offset(leg * ((float)i / steps))) < 3)
                return false;
        return true;
    }

    private void AttackOnExit(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target, bool visible, TimeSpan now)
    {
        if (now < brain.NextExitAttackCheck || HasComp<ActiveDoAfterComponent>(uid) || HasComp<XenoLeapingComponent>(uid))
            return;
        brain.NextExitAttackCheck = now + TimeSpan.FromSeconds(0.2);
        if (!visible)
        {
            if (brain.SupportingMarine is not {} support || TerminatingOrDeleted(support) || !_mob.IsAlive(support) ||
                !_interaction.InRangeUnobstructed(uid, support, 10)) return;
            target = support;
        }
        var here = _xform.GetMapCoordinates(uid);
        var threat = _xform.GetMapCoordinates(target);
        if (CoverAt(threat, here) > 0) return;
        var distance = (here.Position - threat.Position).Length();
        if (TryComp<CMUCasteCombatComponent>(uid, out var kit) &&
            TryMobileCast(uid, brain, kit, target, distance, now))
            return;
        if (brain.UnderPressure && kit == null && TryRunnerStrike(uid, brain, target, distance))
            return;
        if ((brain.UnderPressure || brain.SupportingMarine != null) && _melee.TryGetWeapon(uid, out var weaponId, out var weapon) &&
            weapon.NextAttack <= now && distance <= _range.GetUserLightAttackRange(uid, target, weapon))
            Slash(uid, brain, target, weaponId, weapon);
    }

    // Instant abilities can be used while exiting or between disarms without
    // cancelling the current steering order.
    private bool TryMobileCast(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, float distance, TimeSpan now)
    {
        if (now < kit.NextAbility)
            return false;
        foreach (var (action, range) in kit.Attacks)
        {
            if (distance > range || action.Id is not ("ActionXenoScatteredSpit" or "ActionXenoSlowingSpit" or
                "ActionXenoToxicSpit" or "ActionXenoSpit" or "ActionXenoVenatorCorrosiveSpit" or
                "ActionXenoFireSpikes" or "ActionXenoSpitPraetorian" or "ActionXenoSprayAcidPraetorian" or "ActionXenoAcidShotgun" or
                "ActionXenoTailStab" or "ActionXenoTailStabBoiler" or "ActionXenoTailStabCorrosive" or
                "ActionXenoPunch" or "ActionXenoTailSweep" or "ActionXenoFling" or
                "ActionXenoSprayAcidBoiler" or "ActionXenoSprayAcid" or "ActionXenoTailInjection" or "ActionXenoVenatorAcidBlob" or
                "ActionXenoVenatorEnzymaticBreath" or "ActionXenoRapture" or
                "CMUActionXenoPsychicBlast") || !UsefulAttack(uid, target, action) ||
                !TryCasteAction(uid, brain, target, action)) continue;
            if (kit.SequenceTarget == target && kit.FollowUp == action)
                kit.SequenceTarget = null;
            kit.NextAbility = now + TimeSpan.FromSeconds(0.45);
            return true;
        }
        return false;
    }

    // For a reload select a screened endpoint. For a peek select a short, walkable shot from that shelter.
    private EntityCoordinates? FindRangedPosition(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        MapCoordinates threat, EntityCoordinates here, float firingRange)
    {
        var (layer, mask) = _physics.GetHardCollision(uid);
        var bestCost = float.PositiveInfinity;
        EntityCoordinates? best = null;
        var posts = NearbyPosts(uid, here);
        foreach (var (poly, cost) in ReachableFloor(here, layer, mask))
        {
            if (cost > (firingRange > 0 ? 3.5f : 7) || cost >= bestCost || poly.Box.Width < 0.45f || poly.Box.Height < 0.45f) continue;
            var point = poly.Coordinates;
            var world = _xform.ToMapCoordinates(point);
            var gap = (world.Position - threat.Position).Length();
            if (gap < 1.5f || firingRange > 0 && gap > firingRange) continue;
            if (firingRange == 0)
            {
                if (CoverFromThreats(brain, threat, world) < 3) continue;
            }
            else if (CoverAt(threat, world) != 0 || !_steering.CanMoveStraightTo(uid, world) ||
                     !_interaction.InRangeUnobstructed(world, threat, firingRange, predicate: e => e == uid || e == brain.Target))
                continue;
            var score = cost + Math.Abs(gap - kit.FiringDistance) * 0.15f + Crowding(posts, point.Position);
            if (firingRange == 0) score += RecoveryRisk(threat, world);
            if (firingRange > 0 && brain.SupportingMarine != null && CoverAt(brain.SupportPosition, world) < 3)
                continue;
            if (score >= bestCost) continue;
            bestCost = score;
            best = point;
        }
        return best;
    }
}
