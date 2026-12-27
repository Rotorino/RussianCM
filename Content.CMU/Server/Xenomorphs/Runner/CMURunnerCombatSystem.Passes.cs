using System.Numerics;
using Content.Server.NPC.Components;
using Content.Shared._RMC14.Slow;
using Content.Shared.NPC;
using Content.Shared.Weapons.Melee;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    // Steer to the far side from the first step. Targeting the marine's tile
    // would brake the Runner just as it came into claw range.
    private bool TryDriveBy(EntityUid uid, CMURunnerCombatComponent brain, RunnerAmbush plan,
        EntityUid target, MapCoordinates here, MapCoordinates threat, float reach, TimeSpan now)
    {
        var origin = _xform.GetMoverCoordinates(uid);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var toTarget = threat.Position - here.Position;
        var best = float.PositiveInfinity;
        EntityCoordinates? exit = null;
        EntityCoordinates? crossing = null;
        var heading = Vector2.Zero;
        // Lead a moving marine only as far as the next short stride.
        if (plan.Lead is { Tracked: true } lead && lead.Marine == target)
            toTarget += lead.Velocity * 0.14f;
        var contact = here.Offset(toTarget);
        foreach (var (poly, cost) in ReachableFloor(origin, layer, mask))
        {
            if (cost > 9 || poly.Box.Width < 0.55f || poly.Box.Height < 0.55f)
                continue;
            var point = _xform.ToMapCoordinates(poly.Coordinates);
            var leg = point.Position - here.Position;
            var dir = Bearing(leg);
            var along = Vector2.Dot(toTarget, dir);
            var beyond = leg.Length() - along;
            var miss = (toTarget - dir * along).Length();
            var turn = miss > reach - 0.25f || along <= 0 || beyond < 1.25f;
            var distance = Vector2.Distance(point.Position, contact.Position);
            if (distance is < 1.75f or > 5.5f || Vector2.Dot(Bearing(point.Position - contact.Position), Bearing(toTarget)) < -0.25f)
                continue;
            var score = cost * 0.25f + MathF.Abs(distance - 3.5f);
            if (CoverAt(threat, point) < 3)
                score += 2;
            if (plan.Partner is {} other && point.InRange(other.Position, 10) && CoverAt(other.Position, point) < 3)
                score += 5;
            if (score >= best)
                continue;
            turn |= !_steering.CanMoveStraightTo(uid, point);
            EntityCoordinates? stride = null;
            if (turn)
            {
                // The turn is made just inside claw range, never on the
                // marine's center. Native steering still validates both legs.
                var bend = contact.Offset(Bearing(point.Position - contact.Position) * MathF.Min(0.7f, reach * 0.55f));
                stride = _xform.ToCoordinates(origin.EntityId, bend);
                if (_path.GetPoly(stride.Value) is not {} floor || !floor.IsValid() ||
                    CoverAt(here, bend) == 3 || CoverAt(bend, point) == 3)
                    continue;
                score += 1.3f;
            }
            if (score >= best)
                continue;
            best = score;
            exit = poly.Coordinates;
            crossing = stride;
            heading = turn ? Bearing(toTarget) : dir;
        }
        if (exit is not {} destination)
            return false;
        plan.Approach = plan.ReturnPoint = null;
        plan.Phase = AmbushPhase.Intercept;
        plan.Pass = new RunnerPass(destination, heading, now)
        {
            StrikeTarget = target,
            Crossing = crossing,
            Contact = threat,
            MoveUntil = now + TimeSpan.FromSeconds(1.1),
        };
        plan.Deadline = now + TimeSpan.FromSeconds(15);
        SetTactic(plan, RunnerTactic.DriveBy, _xform.GetMoverCoordinates(target), now);
        brain.Decision = RunnerDecision.ClosingToStrike;
        brain.Exchange = ExchangeDecision.Continue;
        brain.PlanReason = "Run past the marine and slash on the way through";
        Move(uid, crossing ?? destination, 0.1f, immediate: true);
        return true;
    }

    private bool ContinuePass(EntityUid uid, CMURunnerCombatComponent brain, RunnerAmbush plan, RunnerPass pass,
        EntityUid target, MapCoordinates threat, MapCoordinates here, bool clear, bool supportOpen,
        float gap, float reach, float swing, float enemy, float hit, float fraction, float remaining, float speed, TimeSpan now,
        EntityUid weaponId, MeleeWeaponComponent weapon)
    {
        var tookHit = brain.TookHit;
        brain.TookHit = false;
        var rooted = HasComp<RMCRootedComponent>(uid);
        var lane = clear && CoverAt(threat, here) < 3;
        var partner = plan.Partner;
        var recent = partner != null && now - partner.Seen < TimeSpan.FromSeconds(3);
        supportOpen |= recent && here.InRange(partner!.Position, 10) && CoverAt(partner.Position, here) < 3;
        var backed = recent && partner!.Position.InRange(threat, 10) && CoverAt(partner.Position, threat) < 3;
        var failed = !rooted && now - pass.Started > TimeSpan.FromSeconds(0.25) &&
                     TryComp<NPCSteeringComponent>(uid, out var steering) && steering.Status == SteeringStatus.NoPath;
        if (pass.CounterPass && pass.StrikeTarget != null &&
            (target != pass.StrikeTarget || !lane || supportOpen || failed ||
             pass.Crossing is not {} contactPoint || !_xform.ToMapCoordinates(contactPoint).InRange(threat, reach) ||
             !SafeReturn(uid, partner, here, threat, _xform.ToMapCoordinates(contactPoint),
                 _xform.ToMapCoordinates(pass.Exit), speed, ExposureBudget(brain, target, partner, remaining), now)))
        {
            pass.StrikeTarget = null;
            pass.Crossing = null;
            pass.MoveUntil = now;
            pass.Review = now;
            pass.Cleared = true;
            pass.NextReturnCheck = now + TimeSpan.FromSeconds(0.25);
            SetTactic(plan, RunnerTactic.Bait, null, now);
        }
        if (pass.StrikeTarget is {} intended)
        {
            var struck = target == intended && clear && gap <= reach && swing <= 0 &&
                         TurnAndSlash(uid, brain, target, here.Position - threat.Position, weaponId, weapon) > 0;
            var passed = Vector2.Dot(pass.Heading, threat.Position - here.Position) < -0.35f ||
                         pass.Crossing is {} bend && here.InRange(_xform.ToMapCoordinates(bend), 0.32f);
            if (!struck && !passed && !here.InRange(_xform.ToMapCoordinates(pass.Exit), 0.42f) &&
                !failed && now < pass.MoveUntil && target == intended)
            {
                brain.Exchange = ExchangeDecision.Continue;
                brain.PlanReason = "Keep moving through claw range";
                Move(uid, pass.Crossing ?? pass.Exit, 0.1f, immediate: true);
                return true;
            }
            pass.StrikeTarget = null;
            pass.Crossing = null;
            pass.MoveUntil = now + TimeSpan.FromSeconds(0.65);
            if (clear)
                pass.Contact = threat;
            // The partner can reach the crossing during the approach. Cut
            // away on the side of the original shelter and keep leap ready.
            if (!pass.CounterPass && recent && here.InRange(partner!.Position, 10) &&
                CoverAt(partner.Position, here) < 3)
            {
                var away = Bearing(here.Position - partner.Position.Position);
                var side = new Vector2(away.Y, -away.X);
                var shelter = _xform.ToMapCoordinates(plan.Corner).Position - here.Position;
                var cut = Bearing(away + side * MathF.CopySign(0.45f, Vector2.Dot(side, shelter)));
                var (layer, mask) = _physics.GetHardCollision(uid);
                for (var distance = 5; distance >= 3; distance--)
                {
                    var exit = _xform.ToCoordinates(pass.Exit.EntityId, here.Offset(cut * distance));
                    if (_path.GetPoly(exit) is not {} floor || !floor.IsValid() ||
                        (floor.Data.CollisionLayer & mask) != 0 || (floor.Data.CollisionMask & layer) != 0 ||
                        (floor.Data.Flags & PathfindingBreadcrumbFlag.Space) != 0)
                        continue;
                    pass.Exit = exit;
                    break;
                }
            }
            SetTactic(plan, RunnerTactic.BreakContact, pass.Exit, now);
        }
        brain.Exchange = ExchangeDecision.Withdraw;
        brain.Decision = RunnerDecision.ReturningToCorner;
        if (rooted)
        {
            brain.PlanReason = "Leave as soon as the leap releases";
            return true;
        }
        if (!pass.Cleared && clear && gap < 2.3f && swing > 0)
            TryRunnerStrike(uid, brain, target, gap);

        // Losing sight of the partner here doesn't mean a return to the
        // previous contact is safe. Check the approach and landing separately.
        var waypoint = _xform.ToMapCoordinates(pass.Exit);
        var arrived = here.InRange(waypoint, 0.42f);
        var changed = !pass.Contact.InRange(threat, 1.6f) ||
                      Vector2.Dot(Bearing(threat.Position - here.Position), pass.Heading) > -0.45f;
        // Distance alone does not end a burst. Don't reverse into the
        // pursuit while either marine still has a shot at the first exit.
        pass.Cleared |= !lane && !supportOpen && !tookHit;
        var finish = lane && enemy <= hit && gap <= reach && swing <= 0;
        if (finish)
        {
            TurnAndSlash(uid, brain, target, here.Position - threat.Position, weaponId, weapon);
            brain.PlanReason = "Finish within claw reach";
            return true;
        }
        if (pass.Cleared && changed && lane && !supportOpen && !tookHit && swing <= 0.15f &&
            gap <= 5 && now >= pass.NextReturnCheck)
        {
            pass.NextReturnCheck = now + TimeSpan.FromSeconds(0.12);
            var isolated = !backed && recent && now - partner!.Seen < TimeSpan.FromSeconds(0.8) &&
                           !partner.Position.InRange(threat, 7);
            if (isolated && fraction > 0.5f && ReadyLeap(uid) != null && HasPounceLane(uid, target))
            {
                plan.Pass = null;
                plan.PassStarted = now;
                plan.FreeFight = true;
                plan.ShortPasses = false;
                SetTactic(plan, RunnerTactic.Pin, _xform.GetMoverCoordinates(target), now);
                return false;
            }
            if (gap > reach && TryCounterPass(uid, brain, plan, target, here, threat, gap, reach, speed, remaining, now))
                return true;
            // No approach. If a pursuer has already rounded the corner,
            // a ready claw costs no movement. Keep steering out on this tick.
            if (gap <= reach && swing <= 0 && ExposureBudget(brain, target, partner, remaining) > 0 &&
                TurnAndSlash(uid, brain, target, here.Position - threat.Position, weaponId, weapon) > 0)
            {
                pass.Cleared = false;
                pass.Contact = threat;
            }
            if (plan.Tactic != RunnerTactic.Bait)
            {
                pass.MoveUntil = pass.Review = now;
                SetTactic(plan, RunnerTactic.Bait, null, now);
            }
            if (gap > reach)
                TryCasteAction(uid, brain, target, "ActionXenoBoneChips");
        }

        // The steering deadline only applies in transit. Once screened,
        // hold the corner for a pursuer. Probe toward a lost contact only
        // if there is a protected route that brings us closer.
        var exposed = lane || supportOpen || tookHit;
        if (!exposed && !arrived && now >= pass.MoveUntil && pass.Cleared && !failed)
        {
            // A turn can cut both sightlines before the intended exit.
            // Don't double back to complete a stale steering request.
            pass.Exit = _xform.GetMoverCoordinates(uid);
            arrived = true;
        }
        if (exposed || !arrived)
        {
            if (exposed && pass.ShelteredSince != null)
                pass.Review = now;
            pass.ShelteredSince = null;
        }
        else
            pass.ShelteredSince ??= now;
        var probe = pass.ShelteredSince is {} since && now - since >= TimeSpan.FromSeconds(2) &&
                    now - brain.SeenAt >= TimeSpan.FromSeconds(2);
        var crossed = recent && partner!.Position.InRange(waypoint, 10) && CoverAt(partner.Position, waypoint) < 3;
        if (!arrived && !failed && now < pass.MoveUntil &&
            (plan.Tactic == RunnerTactic.BreakContact || !crossed || now < plan.Commitment))
        {
            brain.PlanReason = plan.Tactic switch
            {
                RunnerTactic.BreakContact => "Carry the strike through to the exit",
                RunnerTactic.Bait => "Draw the pursuer around the corner before committing",
                _ => "Reach the new angle out of crossfire",
            };
            Move(uid, pass.Exit, 0.18f, immediate: true);
            return true;
        }
        if (now >= pass.Review && (exposed || !arrived || probe))
        {
            pass.Review = now + TimeSpan.FromSeconds(probe ? 0.8 : 0.24);
            var contact = brain.LastSeen is {} last ? _xform.ToMapCoordinates(last) : pass.Contact;
            // A probe is reversible. Use the known short way back if the
            // approaching rifle opens up and that shelter still works.
            EntityCoordinates? goal = null;
            var bait = plan.Tactic == RunnerTactic.Bait;
            if (bait)
                goal = FindBaitCorner(uid, here, contact, partner?.Position, pass.Contact);
            if (goal == null && exposed && pass.ProbeOrigin is {} origin)
            {
                var shelter = _xform.ToMapCoordinates(origin);
                if (!here.InRange(shelter, 0.5f) && CoverAt(contact, shelter) == 3 &&
                    (!recent || CoverAt(partner!.Position, shelter) == 3) && _steering.CanMoveStraightTo(uid, shelter))
                    goal = origin;
                pass.ProbeOrigin = null;
            }
            goal ??= FindPassFlank(uid, here, contact, recent ? partner!.Position : null, pass, probe);
            if (goal is {} next)
            {
                pass.ProbeOrigin = probe ? pass.Exit : null;
                pass.ShelteredSince = null;
                pass.PreviousExit = pass.Exit;
                pass.Exit = next;
                pass.MoveUntil = now + TimeSpan.FromSeconds(1.25);
                arrived = false;
                SetTactic(plan, bait ? RunnerTactic.Bait : RunnerTactic.Relocate, next, now);
            }
        }
        if (arrived && !exposed)
        {
            SetTactic(plan, RunnerTactic.Reassess, pass.Exit, now);
            brain.Decision = RunnerDecision.AmbushingCorner;
            brain.PlanReason = "Watch the new angle for a separated pursuer";
            _steering.Unregister(uid);
        }
        else
        {
            brain.PlanReason = plan.Tactic == RunnerTactic.Bait ? "Too exposed on the way out, bait the pursuer closer"
                : backed || supportOpen ? "Both marines cover the return, move around them"
                : probe ? "Check the last sighting from behind cover"
                : lane && fraction <= 0.5f ? "Draw the pursuer closer behind cover"
                : "Change the angle before attacking again";
            Move(uid, pass.Exit, 0.18f, immediate: true);
        }
        return true;
    }

    // Estimate the next burst from this shooter's last burst. The current
    // incoming DPS decays in cover, but the rifle doesn't get any weaker.
    private static (float Hit, float Interval) RifleBurst(CMURunnerCombatComponent brain, EntityUid marine)
    {
        if (!brain.IncomingByMarine.TryGetValue(marine, out var hits) || hits.Count == 0)
            return (40, 0.25f);
        var damage = hits[^1].Damage;
        var interval = 0.25f;
        for (var i = hits.Count - 1; i > 0; i--)
        {
            var elapsed = (float) (hits[i].Time - hits[i - 1].Time).TotalSeconds;
            if (elapsed > 0.6f)
                break;
            interval = Math.Clamp(elapsed, 0.1f, interval);
            damage = MathF.Max(damage, hits[i - 1].Damage);
        }
        return (damage, interval);
    }

    private static float ExposureBudget(CMURunnerCombatComponent brain, EntityUid target,
        RunnerSighting? partner, float remaining)
    {
        var (shot, interval) = RifleBurst(brain, target);
        // Keep a round in reserve for an unseen rifle or a late turn.
        var reserve = partner == null ? shot : RifleBurst(brain, partner.Marine).Hit;
        var hits = MathF.Ceiling((remaining - reserve) / shot) - 1;
        return hits * interval - 0.08f; // turning and accelerating out of contact
    }

    private bool SafeReturn(EntityUid uid, RunnerSighting? support, MapCoordinates here,
        MapCoordinates threat, MapCoordinates strike, MapCoordinates exit, float speed, float budget, TimeSpan now)
    {
        var stride = strike.Position - here.Position;
        var escape = exit.Position - strike.Position;
        var approach = stride.Length();
        var length = escape.Length();
        if (approach / speed > budget || CoverAt(threat, exit) < 3 || !_steering.CanMoveStraightTo(uid, exit))
            return false;

        var origin = _xform.GetMoverCoordinates(uid);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var seconds = 0f;
        var fresh = support != null && now - support.Seen < TimeSpan.FromSeconds(3);
        // Check both legs at less than half-tile intervals, including
        // the actual strike. A protected destination alone is insufficient.
        for (var leg = 0; leg < 2; leg++)
        {
            var distance = leg == 0 ? approach : length;
            var steps = Math.Max(1, (int) MathF.Ceiling(distance / 0.4f));
            var delta = (leg == 0 ? stride : escape) / steps;
            for (var i = 1; i <= steps; i++)
            {
                var sample = (leg == 0 ? here : strike).Offset(delta * i);
                var cell = _xform.ToCoordinates(origin.EntityId, sample);
                if (_path.GetPoly(cell) is not {} floor || !floor.IsValid() ||
                    (floor.Data.Flags & (PathfindingBreadcrumbFlag.Space | PathfindingBreadcrumbFlag.Climb)) != 0 ||
                    (floor.Data.CollisionLayer & mask) != 0 || (floor.Data.CollisionMask & layer) != 0)
                    return false;
                if (fresh && sample.InRange(support!.Position, 10) && CoverAt(support.Position, sample) < 3)
                    return false;
                if (CoverAt(threat, sample) < 3)
                    seconds += distance / steps / speed;
            }
        }
        return seconds <= budget;
    }

    private bool TryCounterPass(EntityUid uid, CMURunnerCombatComponent brain, RunnerAmbush plan,
        EntityUid target, MapCoordinates here, MapCoordinates threat, float gap, float reach,
        float speed, float remaining, TimeSpan now)
    {
        var heading = Bearing(threat.Position - here.Position);
        var strike = here.Offset(heading * MathF.Max(0, gap - reach + 0.12f));
        var budget = ExposureBudget(brain, target, plan.Partner, remaining);
        if (Vector2.Distance(here.Position, strike.Position) / speed > budget ||
            !_steering.CanMoveStraightTo(uid, strike))
            return false;
        var origin = _xform.GetMoverCoordinates(uid);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var best = float.PositiveInfinity;
        EntityCoordinates? exit = null;
        foreach (var (poly, cost) in ReachableFloor(origin, layer, mask))
        {
            if (cost > 6 || poly.Box.Width < 0.6f || poly.Box.Height < 0.6f)
                continue;
            var point = _xform.ToMapCoordinates(poly.Coordinates);
            var distance = Vector2.Distance(strike.Position, point.Position);
            if (distance < 1 || distance >= best || point.InRange(threat, reach) ||
                !SafeReturn(uid, plan.Partner, here, threat, strike, point, speed, budget, now))
                continue;
            best = distance;
            exit = poly.Coordinates;
        }
        if (exit is not {} destination)
            return false;
        var bend = _xform.ToCoordinates(origin.EntityId, strike);
        plan.Pass = new RunnerPass(destination, heading, now)
        {
            CounterPass = true,
            StrikeTarget = target,
            Crossing = bend,
            Contact = threat,
            MoveUntil = now + TimeSpan.FromSeconds(0.65),
        };
        plan.Deadline = now + TimeSpan.FromSeconds(15);
        SetTactic(plan, RunnerTactic.DriveBy, destination, now);
        brain.Decision = RunnerDecision.ClosingToStrike;
        brain.Exchange = ExchangeDecision.Continue;
        brain.PlanReason = "Slash at the edge of reach and cut directly behind cover";
        Move(uid, bend, 0.1f, immediate: true);
        return true;
    }

    private EntityCoordinates? FindBaitCorner(EntityUid uid, MapCoordinates here, MapCoordinates threat,
        MapCoordinates? partner, MapCoordinates previousContact)
    {
        var origin = _xform.GetMoverCoordinates(uid);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var best = float.PositiveInfinity;
        EntityCoordinates? goal = null;
        foreach (var (poly, cost) in ReachableFloor(origin, layer, mask))
        {
            if (cost is < 0.6f or > 5 || poly.Box.Width < 0.6f || poly.Box.Height < 0.6f)
                continue;
            var point = _xform.ToMapCoordinates(poly.Coordinates);
            if (CoverAt(threat, point) < 3 || point.InRange(threat, 1.5f))
                continue;
            var score = cost + MathF.Abs(Vector2.Distance(point.Position, threat.Position) - 3);
            var step = threat.Offset(Bearing(point.Position - threat.Position) * 1.2f);
            if (CoverAt(step, point) < 3)
                score += 3;
            if (partner is {} other && CoverAt(other, point) < 3)
                score += 6;
            // Don't offer the same lane to the supporting rifle as it
            // advances through the last fight, even after losing sight of it.
            if (CoverAt(previousContact, point) < 3)
                score += 5;
            if (point.InRange(previousContact, Vector2.Distance(here.Position, previousContact.Position)))
                score += 2;
            if (score >= best || !_steering.CanMoveStraightTo(uid, point))
                continue;
            goal = poly.Coordinates;
            best = score;
        }
        return goal;
    }

    private EntityCoordinates? FindPassFlank(EntityUid uid, MapCoordinates here, MapCoordinates contact,
        MapCoordinates? partner, RunnerPass pass, bool probe)
    {
        var origin = _xform.GetMoverCoordinates(uid);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var best = float.PositiveInfinity;
        EntityCoordinates? goal = null;
        foreach (var (poly, cost) in ReachableFloor(origin, layer, mask))
        {
            if (cost is < 1.5f or > 8 || poly.Box.Width < 0.6f || poly.Box.Height < 0.6f)
                continue;
            var point = _xform.ToMapCoordinates(poly.Coordinates);
            if (pass.PreviousExit is {} previous && point.InRange(_xform.ToMapCoordinates(previous), 1.4f))
                continue;
            var range = Vector2.Distance(point.Position, contact.Position);
            if (range is < 2.5f or > 9 || point.InRange(pass.Contact, 2.5f))
                continue;
            var score = cost * 0.45f + MathF.Abs(range - 4.3f);
            if (probe)
            {
                if (cost > 3.5f || range + 1 > Vector2.Distance(here.Position, contact.Position) ||
                    CoverAt(contact, point) < 3 || partner is {} watch && CoverAt(watch, point) < 3)
                    continue;
                var safe = true;
                for (var i = 1; i < 4; i++)
                {
                    var sample = here.Offset((point.Position - here.Position) * (i / 4f));
                    if (CoverAt(contact, sample) == 3 && (partner == null || CoverAt(partner.Value, sample) == 3))
                        continue;
                    safe = false;
                    break;
                }
                if (!safe)
                    continue;
            }
            if (partner is {} other)
            {
                // A lane just outside range will open as the partner advances.
                var closing = other.Offset(Bearing(point.Position - other.Position) * 1.6f);
                if (point.InRange(other, 10) && CoverAt(other, point) < 3)
                    score += 12;
                if (point.InRange(closing, 10) && CoverAt(closing, point) < 3)
                    score += 5;
                var toward = Bearing(other.Position - here.Position);
                score += Vector2.Dot(point.Position - here.Position, toward) * 1.5f;
            }
            if (CoverAt(contact, point) < 3)
                score += 9;
            var step = contact.Offset(Bearing(point.Position - contact.Position) * 1.25f);
            if (CoverAt(step, point) < 3)
                score += 2;
            // Avoid crossing the old contact when choosing a different side.
            var middle = here.Offset((point.Position - here.Position) * 0.5f);
            if (middle.InRange(contact, 2.1f) || partner is {} ally && middle.InRange(ally, 10) && CoverAt(ally, middle) < 3)
                score += 5;
            if (score >= best || !_steering.CanMoveStraightTo(uid, point))
                continue;
            best = score;
            goal = poly.Coordinates;
        }
        return goal;
    }
}
