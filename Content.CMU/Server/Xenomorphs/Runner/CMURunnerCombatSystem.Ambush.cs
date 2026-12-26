using System.Numerics;
using Content.Server.NPC.Components;
using Content.Shared._RMC14.Pulling;
using Content.Shared._RMC14.Slow;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared.Movement.Pulling.Systems;
using Content.Shared.NPC;
using Content.Shared.Stunnable;
using Content.Shared.Weapons.Melee;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private PullingSystem _pulling = default!;
    [Dependency] private RMCPullingSystem _rmcPulling = default!;

    // A pounce pins the victim but also roots the Runner. Break both lanes before
    // committing. Look for a sheltered turn, a narrow entrance, then space just
    // inside that room to pull the first pursuer away from the entrance.
    private bool PlanAmbush(EntityUid uid, CMURunnerCombatComponent brain, MapCoordinates threat, TimeSpan now)
    {
        var start = _xform.GetMoverCoordinates(uid);
        // Leave a guard at a good corner and let the other Runner find
        // another angle or continue the normal contact evaluation.
        List<Vector2>? excluded = null;
        if (TryComp<CMUCasteCoordinationComponent>(uid, out var group))
        {
            if (now < group.ReconsiderCorner && group.ColdCorner is {} cold && cold.EntityId == start.EntityId)
                (excluded ??= new()).Add(cold.Position);
            foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(uid), 8))
            {
                if (ally.Owner != uid && _mob.IsAlive(ally.Owner) && _coordinationHive.FromSameHive(uid, ally.Owner) &&
                    TryComp<CMURunnerCombatComponent>(ally.Owner, out var other) &&
                    other.Ambush is {} active && active.Corner.EntityId == start.EntityId)
                    (excluded ??= new()).Add(active.Corner.Position);
            }
        }
        bool Unavailable(Vector2 point)
        {
            if (excluded == null) return false;
            foreach (var cornerPosition in excluded)
                if (Vector2.DistanceSquared(cornerPosition, point) < 6.25f)
                    return true;
            return false;
        }

        var (layer, mask) = _physics.GetHardCollision(uid);
        var best = float.PositiveInfinity;
        var posts = NearbyPosts(uid, start);
        EntityCoordinates? first = null;
        foreach (var (poly, cost) in ReachableFloor(start, layer, mask))
        {
            if (cost > 5 || poly.Box.Width < 0.6f || poly.Box.Height < 0.6f)
                continue;
            var step = poly.Coordinates;
            var point = _xform.ToMapCoordinates(step);
            var distance = Vector2.Distance(step.Position, start.Position);
            var score = distance + Vector2.Distance(point.Position, threat.Position) * 0.45f + Crowding(posts, step.Position);
            if (distance is < 0.5f or > 3.7f || score >= best ||
                Unavailable(step.Position) ||
                CoverFromThreats(brain, threat, point) < 3 || !_steering.CanMoveStraightTo(uid, point))
                continue;
            best = score;
            first = step;
        }
        if (first is not {} corner)
            return false;

        // Work in grid space. A one or two tile opening needs a solid edge on
        // each side. Leave the final decision about climbs to native steering.
        bool Walkable(EntityCoordinates cell, bool allowClimb = false)
        {
            if (_path.GetPoly(cell) is not {} poly || !poly.IsValid() ||
                (poly.Data.Flags & PathfindingBreadcrumbFlag.Space) != 0)
                return false;
            if ((poly.Data.Flags & PathfindingBreadcrumbFlag.Climb) != 0)
                return allowClimb;
            return (poly.Data.CollisionLayer & mask) == 0 && (poly.Data.CollisionMask & layer) == 0;
        }

        var delta = corner.Position - start.Position;
        var forward = MathF.Abs(delta.X) > MathF.Abs(delta.Y)
            ? new Vector2(MathF.Sign(delta.X), 0)
            : new Vector2(0, MathF.Sign(delta.Y));
        var side = new Vector2(-forward.Y, forward.X);
        best = float.NegativeInfinity;
        foreach (var (poly, cost) in ReachableFloor(corner, layer, mask))
        {
            var inside = poly.Coordinates;
            var leg = inside.Position - corner.Position;
            if (poly.Box.Width < 0.7f || poly.Box.Height < 0.7f ||
                Vector2.Dot(leg, forward) is < 2 or > 6 || leg.Length() < 3.5f)
                continue;
            var door = inside.Offset(-forward);
            if (!Walkable(door) || !Walkable(door.Offset(-forward)) || !Walkable(inside.Offset(forward)))
                continue;
            var left = Walkable(door.Offset(side));
            var right = Walkable(door.Offset(-side));
            if (left && right || left && Walkable(door.Offset(2 * side)) ||
                right && Walkable(door.Offset(-2 * side)) ||
                CoverFromThreats(brain, threat, _xform.ToMapCoordinates(inside)) < 3)
                continue;

            for (var sign = -1; sign <= 1; sign += 2)
            {
                var lateral = side * sign;
                for (var depth = 1; depth <= 8; depth++)
                {
                    var pocket = inside.Offset(forward * depth + lateral);
                    if (!Walkable(pocket, true))
                        break;
                    if (depth < 3 || !Walkable(pocket))
                        continue;
                    var score = depth - cost * 0.2f + (Walkable(pocket.Offset(lateral)) ? 0 : 2) +
                                (Walkable(pocket.Offset(forward)) ? 0 : 1);
                    if (score <= best || CoverFromThreats(brain, threat, _xform.ToMapCoordinates(pocket)) < 3)
                        continue;
                    best = score;
                    brain.Ambush = new RunnerAmbush(corner, inside, pocket, now);
                }
            }
        }
        brain.Ambush ??= new RunnerAmbush(corner, corner, corner, now);
        StartAttackManeuver(uid, brain, RunnerDecision.ReturningToCorner);
        brain.CombatPosition = null;
        return true;
    }

    private void StopAmbush(EntityUid uid, CMURunnerCombatComponent brain)
    {
        if (brain.Ambush?.Pulled is {} pulled && !TerminatingOrDeleted(pulled))
            _rmcPulling.TryStopUserPullIfPulling(uid, pulled);
        brain.Ambush = null;
        if (brain.Decision is RunnerDecision.AmbushingCorner or RunnerDecision.ReturningToCorner)
        {
            _steering.Unregister(uid);
            brain.Decision = RunnerDecision.Assessing;
            brain.PlanReason = "";
        }
    }

    private void FocusPursuer(CMURunnerCombatComponent brain, EntityUid old, EntityUid target, TimeSpan now)
    {
        brain.Target = target;
        brain.SupportingMarine = old;
        brain.SupportPosition = _xform.GetMapCoordinates(old);
        brain.SupportSeenUntil = now + TimeSpan.FromSeconds(2.5);
        brain.LastSeen = _xform.GetMoverCoordinates(target);
        brain.SeenAt = now;
        brain.TackleTarget = target;
        brain.TackleUntil = now + TimeSpan.FromSeconds(8);
    }

    private bool RunAmbush(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        MapCoordinates threat, Vector2 offset, bool clear, bool observed, bool supportOpen, float gap, float reach,
        float swing, float enemy, float hit, float fraction, float remaining, float speed, TimeSpan now,
        EntityUid weaponId, MeleeWeaponComponent weapon)
    {
        if (brain.Ambush == null)
        {
            // Take a short crossing or a close finish immediately. Only draw a fresh
            // pair into a room when both could cover a long approach.
            if (!clear || !supportOpen || gap <= 5 || enemy <= hit * 3 || brain.TackleTarget != null ||
                now < brain.NextAmbush || brain.LastClaw != null || ReadyLeap(uid) == null ||
                HasComp<StunnedComponent>(target))
                return false;
            brain.NextAmbush = now + TimeSpan.FromSeconds(1);
            if (!PlanAmbush(uid, brain, threat, now))
                return false;
        }
        var plan = brain.Ambush!;
        if (now >= plan.Deadline || !plan.Pocket.IsValid(EntityManager) ||
            plan.Pocket.EntityId != _xform.GetMoverCoordinates(uid).EntityId)
        {
            StopAmbush(uid, brain);
            return false;
        }

        brain.NextThink = now + _time.TickPeriod;
        var here = _xform.GetMapCoordinates(uid);
        ReviewChase(uid, brain, plan, target, observed, threat, here, now, brain.TookHit);
        if (plan.Pass is {} pass && ContinuePass(uid, brain, plan, pass, target, threat, here, clear,
                supportOpen, gap, reach, swing, enemy, hit, fraction, remaining, speed, now, weaponId, weapon))
            return true;
        if (plan.Tactic == RunnerTactic.BreakContact &&
            plan.Partner is {} last && now - last.Seen < TimeSpan.FromSeconds(0.6) &&
            CoverAt(last.Position, _xform.ToMapCoordinates(plan.Entrance)) < 3)
        {
            StopAmbush(uid, brain);
            brain.NextAmbush = now + TimeSpan.FromSeconds(2);
            return false;
        }
        brain.TookHit = false;
        var visibleLane = clear && CoverAt(threat, here) < 3;
        if (plan.Phase == AmbushPhase.BreakSight && here.InRange(_xform.ToMapCoordinates(plan.Corner), 0.42f))
            plan.Phase = AmbushPhase.CrossEntrance;
        if (plan.Phase == AmbushPhase.CrossEntrance && here.InRange(_xform.ToMapCoordinates(plan.Entrance), 0.45f))
            plan.Phase = AmbushPhase.DrawPursuit;

        // A miss says nothing about the partner's sightline. Turn on an
        // isolated pursuer as soon as it comes into reach, even mid-route.
        if (plan.Phase != AmbushPhase.Intercept)
        {
            var arriving = plan.Phase == AmbushPhase.WatchEntrance;
            var cutting = plan.Approach != null;
            var backed = (cutting || plan.Tactic == RunnerTactic.BreakContact) &&
                         plan.Partner is {} partnerTrack && now - partnerTrack.Seen < TimeSpan.FromSeconds(2.5)
                         && partnerTrack.Position.InRange(threat, 10) && CoverAt(partnerTrack.Position, threat) < 3;
            // When a marine backpedals and the partner rushes past, take one
            // hit on the exposed contact. Leave before the distant marine closes.
            var runningPass = plan.Tactic == RunnerTactic.Pursue && !supportOpen && fraction > 0.55f &&
                              plan.Partner is {} other && !here.InRange(other.Position, 5.5f) &&
                              gap <= 4.9f && ReadyLeap(uid) != null;
            var passingLane = cutting && !supportOpen && !backed && gap is > 1.5f and < 4.5f &&
                              plan.Tactic != RunnerTactic.Skirmish && fraction > 0.3f;
            if (visibleLane && (runningPass || passingLane) && swing < 0.18f && TryDriveBy(uid, brain, plan, target,
                    here, threat, reach, now))
                return true;
            if (cutting && visibleLane && backed && !runningPass && gap is > 1.5f and <= 7 && plan.Tactic != RunnerTactic.Skirmish)
            {
                TryRunnerStrike(uid, brain, target, gap);
                if (FindPassExit(uid, here, threat, plan.Partner!.Position) is {} exit)
                {
                    SetTactic(plan, RunnerTactic.Skirmish, exit, now);
                    plan.Approach = exit;
                    plan.OpportunityUntil = now + TimeSpan.FromSeconds(1.6);
                }
                else
                {
                    AbandonApproach(plan, now);
                    cutting = false;
                }
            }
            var exiting = plan.Tactic == RunnerTactic.Skirmish && now < plan.Commitment;
            if (!exiting && visibleLane && (runningPass || gap < 1.5f || gap <= 4.9f && (!supportOpen || arriving) && !backed))
            {
                // A long tackle can outlast the leap stun. A badly wounded
                // Runner may not survive even one more burst on recovery.
                plan.ShortPasses = runningPass || arriving && (fraction < 0.17f || swing > 0.35f) ||
                                   cutting && (supportOpen || backed);
                if (cutting)
                {
                    plan.Approach = null;
                    plan.FreeFight = true;
                    plan.PassStarted = now;
                }
                SetTactic(plan, plan.ShortPasses ? RunnerTactic.QuickPass : RunnerTactic.Pin,
                    _xform.GetMoverCoordinates(target), now);
                plan.Phase = AmbushPhase.Intercept;
                plan.Deadline = now + TimeSpan.FromSeconds(15);
            }
            else
            {
                if (visibleLane && gap < 4)
                    TryRunnerStrike(uid, brain, target, gap);
                var goal = plan.Destination ?? plan.Pocket;
                var arrived = here.InRange(_xform.ToMapCoordinates(goal), 0.4f);
                if (cutting)
                {
                    if (exiting && HasComp<RMCRootedComponent>(uid))
                    {
                        if (clear && gap <= reach && swing <= 0)
                            Slash(uid, brain, target, weaponId, weapon);
                        brain.PlanReason = "Strike while rooted, then leave the crossing";
                        brain.Decision = RunnerDecision.Pressing;
                        brain.Exchange = ExchangeDecision.Continue;
                        return true;
                    }
                    brain.Exchange = ExchangeDecision.Continue;
                    brain.Decision = arrived ? RunnerDecision.WaitingForOpening : RunnerDecision.ClosingToStrike;
                    brain.PlanReason = plan.Tactic switch
                    {
                        RunnerTactic.Skirmish => "Use bone chips and shift out of the partner's reach",
                        RunnerTactic.Pursue => "Cut across the retreat before the pair regroups",
                        _ => "Meet the pursuer while the partner falls behind",
                    };
                    if (arrived)
                        _steering.Unregister(uid);
                    else
                        Move(uid, goal, 0.18f, immediate: true);
                    return true;
                }
                if (arrived && (visibleLane || supportOpen && CoverAt(brain.SupportPosition, here) < 3) ||
                    !arrived && TryComp<NPCSteeringComponent>(uid, out var steering) &&
                    steering.Status == SteeringStatus.NoPath)
                {
                    StopAmbush(uid, brain);
                    return false;
                }
                brain.Decision = arrived ? RunnerDecision.AmbushingCorner : RunnerDecision.ReturningToCorner;
                brain.Exchange = arrived ? ExchangeDecision.Assessing : ExchangeDecision.Withdraw;
                brain.PlanReason = plan.Phase switch
                {
                    AmbushPhase.BreakSight => "Break both firing lines",
                    AmbushPhase.CrossEntrance when plan.Tactic == RunnerTactic.BreakContact => "The opening closed, leave the crossing",
                    AmbushPhase.CrossEntrance => "Draw the pursuit through the narrow entrance",
                    AmbushPhase.WatchEntrance => "Watch for the remaining marine",
                    _ => arrived ? "Wait for one marine to clear the corner" : "Make room to pull the first pursuer",
                };
                if (arrived)
                    _steering.Unregister(uid);
                else
                    Move(uid, goal, 0.18f, immediate: true);
                return true;
            }
        }
        // A running pass has its own exit. Don't start a long tackle or
        // try to pull the victim all the way back to a previous ambush.
        if (plan.FreeFight && !plan.Second && enemy > hit && (supportOpen || plan.ShortPasses) &&
            (brain.LastClaw is {} slash && slash.Target == target && slash.Time >= plan.PassStarted ||
             supportOpen && HasComp<StunnedComponent>(target) && swing > 0.35f))
        {
            var exit = plan.Partner is {} support
                ? FindPassExit(uid, here, threat, support.Position) : null;
            plan.Pass = new RunnerPass(exit ?? plan.Corner, Bearing(-offset), now)
            {
                Contact = threat,
                MoveUntil = now + TimeSpan.FromSeconds(1.35),
            };
            plan.FreeFight = plan.ShortPasses = false;
            SetTactic(plan, RunnerTactic.BreakContact, plan.Pass.Exit, now);
            brain.PlanReason = "Break off after the strike and look for another opening";
            brain.Exchange = ExchangeDecision.Withdraw;
            brain.Decision = RunnerDecision.ReturningToCorner;
            if (!HasComp<RMCRootedComponent>(uid))
                Move(uid, plan.Pass.Exit, 0.18f, immediate: true);
            return true;
        }
        if (plan.ShortPasses && (!supportOpen || plan.FreeFight))
        {
            brain.Exchange = ExchangeDecision.Continue;
            if (FightSurvivor(uid, brain, plan, target, threat, offset, clear, gap, reach, swing, enemy, hit, now, weaponId, weapon))
                return true;
            StopAmbush(uid, brain);
            return false;
        }
        if (!clear && (brain.LastSeen == null || now - brain.SeenAt > TimeSpan.FromSeconds(1.5)))
        {
            StopAmbush(uid, brain);
            return false;
        }

        var stunned = clear && HasComp<StunnedComponent>(target);
        brain.Exchange = ExchangeDecision.Continue;
        // Only leave a secured knockdown. A fresh pursuer can otherwise
        // shoot throughout the full sequence of claw attacks.
        if (stunned && plan.Pinned == target && enemy > hit * 2 && supportOpen && swing <= 0.35f &&
            brain.SupportingMarine is {} incoming && !HasComp<StunnedComponent>(incoming) &&
            _interaction.InRangeUnobstructed(uid, incoming, 5.5f) &&
            Launch(uid, brain, incoming, here.Position - _xform.GetWorldPosition(incoming), false))
        {
            if (plan.Pulled == target)
                _rmcPulling.TryStopUserPullIfPulling(uid, target);
            plan.Pulled = null;
            plan.Interrupted = target;
            FocusPursuer(brain, target, incoming, now);
            brain.PlanReason = "Stop the partner while the first marine is pinned";
            return true;
        }
        var recovering = stunned && plan.Pinned != target && !HeldThrough(target, now + TimeSpan.FromSeconds(0.3)) &&
                         !HasComp<LeapIncapacitatedComponent>(target);
        if (clear && (!stunned || recovering) && gap is > 0.02f and < 5.5f && TackleProgress(uid, target, now) == 0 &&
            Launch(uid, brain, target, offset, false))
        {
            brain.PlanReason = "Pounce before the pursuer can back out";
            return true;
        }
        if (plan.Pulled is {} held && (TerminatingOrDeleted(held) || !_rmcPulling.IsPulling((uid, null), (held, null))))
            plan.Pulled = null;
        if (!plan.FreeFight && stunned && gap < 1.4f && !plan.Second && plan.Interrupted == null && plan.Pulled == null &&
            _pulling.TryStartPull(uid, target))
            plan.Pulled = target;

        // Build tackle progress during the leap stun. A second leap can erase
        // that progress. Only start spending swings on claws once the longer
        // knockdown is confirmed, or when a short finish is already available.
        var pin = stunned && TryComp<LeapIncapacitatedComponent>(target, out var leap) && leap.RecoverAt > now;
        var building = enemy > hit * 2 && (pin || !stunned ||
            TackleProgress(uid, target, now) > 0 && !HeldThrough(target, now + TimeSpan.FromSeconds(0.15)));
        if (clear && gap <= reach && swing <= 0)
        {
            if (building)
            {
                _combat.SetInCombatMode(uid, true);
                if (_melee.AttemptDisarmAttack(uid, weaponId, weapon, target))
                {
                    CountAbility(brain, "ActionXenoTackleAttempt");
                    if (HeldThrough(target, now + TimeSpan.FromSeconds(3)))
                    {
                        plan.Pinned = target;
                        CountAbility(brain, "ActionXenoKnockdown");
                        CallPartner(uid, target, "ActionXenoKnockdown");
                        if (plan.Interrupted is {} first && !TerminatingOrDeleted(first) && _mob.IsAlive(first) &&
                            _interaction.InRangeUnobstructed(uid, first, 6))
                        {
                            plan.Interrupted = null;
                            FocusPursuer(brain, target, first, now);
                            brain.PlanReason = "Return to the wounded marine while both are down";
                            return true;
                        }
                    }
                }
            }
            else
                Slash(uid, brain, target, weaponId, weapon);
        }
        else if (clear)
            TryRunnerStrike(uid, brain, target, gap);

        brain.Decision = RunnerDecision.Pressing;
        brain.PlanReason = !clear ? "Check the last sighting" : building ? "Extend the pin with a tackle"
            : stunned ? "Finish the pinned marine" : "Finish the wounded marine";
        if (stunned && plan.Pulled == target && !here.InRange(_xform.ToMapCoordinates(plan.Pocket), 0.35f))
        {
            brain.PlanReason = "Pull the pinned marine out of the partner's sight";
            Move(uid, plan.Pocket, 0.1f, immediate: true);
        }
        else if (stunned && supportOpen && brain.SupportingMarine is {} partner &&
                 !HeldThrough(partner, now + TimeSpan.FromSeconds(0.4)) &&
                 ShelteredStrike(uid, brain, target, here, threat, reach, now))
            brain.PlanReason = "Stay in claw range behind the wall";
        else if (stunned && gap < reach - 0.2f)
            _steering.Unregister(uid);
        else
            Move(uid, clear ? _xform.GetMoverCoordinates(target) : brain.LastSeen!.Value, 0.5f, immediate: true);
        return true;
    }

    // Once the partner is alone we no longer need a long tackle. Spend
    // the front of each pounce on damage and the end on reaching cover.
    private bool FightSurvivor(EntityUid uid, CMURunnerCombatComponent brain, RunnerAmbush plan,
        EntityUid target, MapCoordinates threat, Vector2 offset, bool clear, float gap, float reach,
        float swing, float enemy, float hit, TimeSpan now, EntityUid weaponId, MeleeWeaponComponent weapon)
    {
        var here = _xform.GetMapCoordinates(uid);
        var remaining = clear && TryComp<LeapIncapacitatedComponent>(target, out var pin)
            ? (float) (pin.RecoverAt - now).TotalSeconds : 0;
        var held = clear && HeldThrough(target, now + TimeSpan.FromSeconds(0.3));
        if (!held && remaining <= 0 && clear && gap is > 0.01f and < 5.5f && Launch(uid, brain, target, offset, false))
        {
            plan.ReturnPoint = null;
            brain.PlanReason = plan.Second ? "Pounce as the survivor rounds the corner" : "Pounce on the separated marine";
            return true;
        }

        if (clear && gap <= reach && swing <= 0)
            Slash(uid, brain, target, weaponId, weapon);
        else if (clear)
            TryRunnerStrike(uid, brain, target, gap);

        if (!_mob.IsAlive(target))
            return true;
        if (clear && (remaining > 0.67f || remaining <= 0 && held || enemy <= hit))
        {
            brain.Decision = RunnerDecision.Pressing;
            brain.PlanReason = "Strike before the marine gets up";
            if (gap < reach - 0.18f)
                _steering.Unregister(uid);
            else
                Move(uid, _xform.GetMoverCoordinates(target), 0.35f, immediate: true);
            return true;
        }

        if (plan.ReturnPoint == null && remaining > 0 && plan.Review <= now)
        {
            plan.ReturnPoint = FindPounceExit(uid, threat, offset);
            plan.Review = now + TimeSpan.FromSeconds(2.45);
        }
        if (plan.ReturnPoint is {} exit && exit.IsValid(EntityManager) && now < plan.Review &&
            !(clear && ReadyLeap(uid) != null && remaining <= 0))
        {
            var arrived = here.InRange(_xform.ToMapCoordinates(exit), 0.38f);
            if (!arrived || !clear)
            {
                brain.Decision = arrived ? RunnerDecision.AmbushingCorner : RunnerDecision.ReturningToCorner;
                brain.PlanReason = arrived ? "Let the survivor come around the bend" : "Break sight before the pin ends";
                brain.Exchange = ExchangeDecision.Withdraw;
                if (arrived)
                    _steering.Unregister(uid);
                else
                    Move(uid, exit, 0.16f, immediate: true);
                return true;
            }
        }
        plan.ReturnPoint = null;
        if (!clear && (brain.LastSeen == null || now - brain.SeenAt > TimeSpan.FromSeconds(4)))
            return false;
        brain.Decision = RunnerDecision.ClosingToStrike;
        brain.PlanReason = clear ? "Close on the survivor" : "Check the last sighting";
        Move(uid, clear ? _xform.GetMoverCoordinates(target) : brain.LastSeen!.Value, 0.45f, immediate: true);
        return true;
    }

    private EntityCoordinates? FindPounceExit(EntityUid uid, MapCoordinates threat, Vector2 offset)
    {
        var origin = _xform.GetMoverCoordinates(uid);
        var (layer, mask) = _physics.GetHardCollision(uid);
        EntityCoordinates? best = null;
        var bestScore = float.PositiveInfinity;
        foreach (var (poly, cost) in ReachableFloor(origin, layer, mask))
        {
            if (cost > 8 || poly.Box.Width < 0.55f || poly.Box.Height < 0.55f)
                continue;
            var point = _xform.ToMapCoordinates(poly.Coordinates);
            var distance = Vector2.Distance(point.Position, threat.Position);
            if (distance < 2 || CoverAt(threat, point) < 3)
                continue;
            // A short run should finish in pounce range and stay protected
            // against both a direct chase and a step to either side.
            var toward = Bearing(point.Position - threat.Position);
            var side = new Vector2(-toward.Y, toward.X) * 0.48f;
            var score = cost + MathF.Abs(distance - 4.2f) * 1.7f;
            if (CoverAt(threat.Offset(toward * 1.55f), point) < 3)
                score += 4;
            if (CoverAt(threat.Offset(side), point) < 3 || CoverAt(threat.Offset(-side), point) < 3)
                score += 3;
            score += 5 * Vector2.Dot(toward, Bearing(-offset));
            if (!_steering.CanMoveStraightTo(uid, point))
                continue;
            if (score >= bestScore)
                continue;
            bestScore = score;
            best = poly.Coordinates;
        }
        return best;
    }
}
