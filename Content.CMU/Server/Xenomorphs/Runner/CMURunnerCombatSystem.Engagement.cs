using System.Numerics;
using Content.Server.CMU14.Xenomorphs.Lurker;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared.Movement.Components;
using Content.Shared.Stunnable;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    // A light caste cannot afford to cross a room twice for every hit. Draw the closer
    // pursuer to a corner and keep a short return path while striking from its edge.
    private bool FightFromCorner(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        MapCoordinates threat, bool clear, float gap, float reach, float swing, float abilityRange,
        bool leap, TimeSpan now, bool fragile)
    {
        var here = _xform.GetMoverCoordinates(uid);
        var world = _xform.ToMapCoordinates(here);
        var covered = CoverFromThreats(brain, threat, world) == 3;
        var damagingStep = clear && (gap <= reach + 0.35f && swing <= 0.12f || gap <= abilityRange);
        if (brain.FightingCorner is {} old && (!old.IsValid(EntityManager) || now >= brain.CornerDeadline ||
            CoverFromThreats(brain, threat, _xform.ToMapCoordinates(old)) < 3))
        {
            brain.FightingCorner = null;
            brain.CornerReview = now >= brain.CornerDeadline ? now + TimeSpan.FromSeconds(1) : now;
            if (brain.Decision is RunnerDecision.AmbushingCorner or RunnerDecision.ReturningToCorner)
                StartAttackManeuver(uid, brain, RunnerDecision.Closing);
        }
        if (brain.FightingCorner == null)
        {
            if (damagingStep || now < brain.CornerReview || brain.EscapePoint != null) return false;
            brain.CornerReview = now + TimeSpan.FromSeconds(0.4);
            var (layer, mask) = _physics.GetHardCollision(uid);
            var best = float.PositiveInfinity;
            // A shallow recess often opens up before a fragile caste gets
            // there. Check the approach to the last sighting as well.
            var posts = NearbyPosts(uid, here);
            var advance = world.Position - threat.Position;
            var nextSight = threat.Offset(Bearing(advance) * MathF.Min(advance.Length() * 0.8f, 3f));
            foreach (var (poly, travel) in ReachableFloor(here, layer, mask))
            {
                if (travel > (fragile ? 6f : 4.5f) || travel >= best || poly.Box.Width < 0.5f || poly.Box.Height < 0.5f) continue;
                var point = _xform.ToMapCoordinates(poly.Coordinates);
                var distance = Vector2.Distance(point.Position, threat.Position);
                var cost = travel + MathF.Abs(distance - 3) * 0.35f + Crowding(posts, poly.Coordinates.Position);
                if (cost >= best || distance < 1.1f || CoverFromThreats(brain, threat, point) < 3 ||
                    !_steering.CanMoveStraightTo(uid, point)) continue;
                if (fragile)
                {
                    if (CoverAt(nextSight, point) < 3) cost += 3;
                    if (_examine.InRangeUnOccluded(nextSight, point, 10, null)) cost += 1;
                    if (cost >= best) continue;
                }
                brain.FightingCorner = poly.Coordinates;
                best = cost;
            }
            if (brain.FightingCorner == null) return false;
            brain.CornerDeadline = now + TimeSpan.FromSeconds(2.5);
            brain.DamageAtCorner = brain.DamageEvents;
        }
        var corner = brain.FightingCorner.Value;
        var destination = _xform.ToMapCoordinates(corner);
        var leg = destination.Position - world.Position;
        var distanceBack = leg.Length();
        // The first bit of cover can disappear on the pursuer's next step.
        // Finish a protected approach unless there's an immediate counter.
        var deeper = covered && fragile && distanceBack > 0.38f && gap > reach + 0.8f &&
                     _steering.CanMoveStraightTo(uid, destination) && ScreenedLeg(world, threat, leg) &&
                     (brain.SupportingMarine == null || ScreenedLeg(world, brain.SupportPosition, leg));
        if (covered && !deeper)
        {
            brain.DamageAtCorner = brain.DamageEvents;
            if (brain.Decision != RunnerDecision.AmbushingCorner)
                StartAttackManeuver(uid, brain, RunnerDecision.AmbushingCorner);
            if (TryComp<CMUCasteCombatComponent>(uid, out var builder) &&
                builder.Stance == CasteStance.DefendWeeds && now >= builder.NextPreparation &&
                builder.Preparation is {} plant && !_weeds.IsOnWeeds(uid))
            {
                // Prepare on the sheltered side of a corner, never stop in view to plant.
                builder.NextPreparation = now + TimeSpan.FromSeconds(1);
                if (TryCasteAction(uid, brain, uid, plant))
                {
                    builder.WeedAnchor = here;
                    builder.NextPreparation = now + TimeSpan.FromSeconds(8);
                }
            }
            brain.PlanReason = "Draw the closer pursuer around the corner";
            brain.TookHit = false;
            brain.NextThink = now + TimeSpan.FromSeconds(0.07);
            return true;
        }
        if (brain.DamageEvents == brain.DamageAtCorner && (damagingStep ||
            clear && distanceBack < 0.9f && (gap < reach + 0.8f || leap && gap < 3.5f)))
            return false;
        if (brain.Decision != RunnerDecision.ReturningToCorner)
            StartAttackManeuver(uid, brain, RunnerDecision.ReturningToCorner);
        brain.Exchange = ExchangeDecision.Withdraw;
        brain.TookHit = false;
        brain.PlanReason = deeper ? "Move deeper before the pursuer rounds the corner" :
            "Cut the firing lane at the nearest corner";
        Move(uid, corner, 0.08f, immediate: fragile);
        AttackOnExit(uid, brain, target, clear, now);
        return true;
    }

    // Step across the entrance while the lead is already approaching.
    // Only use a short leg that keeps the second marine behind a wall
    // and the first close enough for a counter when it rounds the bend.
    private bool DrawAroundBend(EntityUid uid, CMURunnerCombatComponent brain,
        MapCoordinates here, MapCoordinates threat, TimeSpan now, float reach)
    {
        var across = Bearing(here.Position - threat.Position);
        var side = new Vector2(-across.Y, across.X);
        var anchor = _xform.GetMoverCoordinates(uid).EntityId;
        EntityCoordinates? best = null;
        var cost = float.PositiveInfinity;
        for (var sign = -1; sign <= 1; sign += 2)
        {
            for (var i = 1; i <= 4; i++)
            {
                var point = here.Offset(side * (sign * 0.45f * i) + across * 0.25f);
                var distance = Vector2.Distance(threat.Position, point.Position);
                if (distance > reach + 2.3f || CoverAt(brain.SupportPosition, point) < 3)
                    continue;
                var score = distance + i * 0.15f - CoverAt(threat, point) * 0.5f;
                var goal = _xform.ToCoordinates(anchor, point);
                if (score >= cost || _path.GetPoly(goal) is not {} floor || !floor.IsValid() ||
                    !_steering.CanMoveStraightTo(uid, point))
                    continue;
                best = goal;
                cost = score;
            }
        }
        if (best is not {} corner)
            return false;

        brain.Decision = RunnerDecision.ReturningToCorner;
        brain.Exchange = ExchangeDecision.Withdraw;
        brain.TookHit = false;
        brain.PlanReason = "Draw the lead past the edge of cover";
        brain.NextThink = now + _time.TickPeriod * 2;
        Move(uid, corner, 0.12f, immediate: true);
        return true;
    }

    // A stationary target can be struck from either side of a corner.
    // Search the full claw radius before spending a knockdown dodging in the open.
    private bool ShelteredStrike(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        MapCoordinates here, MapCoordinates focus, float reach, TimeSpan now)
    {
        var support = brain.SupportPosition;
        if (here.InRange(focus, reach) && CoverAt(support, here) == 3 &&
            _interaction.InRangeUnobstructed(uid, target, reach))
        {
            brain.CombatPosition = null;
            _steering.Unregister(uid);
            return true;
        }
        if (now < brain.NextShelterCheck)
        {
            if (brain.CombatPosition is not {} saved || !saved.IsValid(EntityManager))
                return false;
            var previous = _xform.ToMapCoordinates(saved);
            if (!previous.InRange(focus, reach) || CoverAt(support, previous) < 3)
                return false;
            Move(uid, saved, 0.1f, immediate: true);
            return true;
        }
        brain.NextShelterCheck = now + TimeSpan.FromSeconds(0.2);
        var grid = _xform.GetMoverCoordinates(uid).EntityId;
        var best = float.PositiveInfinity;
        EntityCoordinates? destination = null;
        for (var i = 0; i < 16; i++)
        {
            var angle = i * MathF.Tau / 16;
            var point = focus.Offset(new Vector2(MathF.Cos(angle), MathF.Sin(angle)) * (reach - 0.15f));
            var distance = Vector2.Distance(here.Position, point.Position);
            if (distance >= best || distance > 2.5f || CoverAt(support, point) < 3 ||
                !_interaction.InRangeUnobstructed(point, focus, reach, predicate: e => e == uid || e == target) ||
                !_steering.CanMoveStraightTo(uid, point))
                continue;
            var goal = _xform.ToCoordinates(grid, point);
            if (_path.GetPoly(goal) is not {} floor || !floor.IsValid()) continue;
            best = distance;
            destination = goal;
        }
        if (destination is not {} step) return false;
        brain.CombatPosition = step;
        brain.NextPositionReview = brain.NextShelterCheck;
        Move(uid, step, 0.1f, immediate: true);
        return true;
    }

    // Compare contact points around the moving target. Score both the approach and the position
    // after arrival. Only terrain can shield the approach from the second marine.
    private void PositionForContact(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        Vector2 velocity, float reach, float firingDistance, TimeSpan now, bool evade)
    {
        var here = _xform.GetMapCoordinates(uid);
        var enemy = _xform.GetMapCoordinates(target);
        var delta = here.Position - enemy.Position;
        var gap = delta.Length();
        var ranged = firingDistance > 0;
        if (!ranged && brain.SupportingMarine != null && gap <= reach + 0.4f &&
            HeldThrough(target, now + TimeSpan.FromSeconds(0.3)) &&
            ShelteredStrike(uid, brain, target, here, enemy, reach, now))
            return;
        // Follow evasive turns in the lead's movement without running straight
        // down the partner's lane during a long series of disarms or swipes.
        if (evade && !ranged && gap <= reach + 1.5f &&
            (brain.SupportingMarine is {} support && !HeldThrough(support, now + TimeSpan.FromSeconds(0.4)) &&
             CoverAt(brain.SupportPosition, here) < 3 ||
             brain.BrokePair && !HasComp<StunnedComponent>(target)) &&
            (!TryComp<CMUCasteCombatComponent>(uid, out var form) ||
             form.Stance == CasteStance.DefendWeeds ||
             form.Stance == CasteStance.Skirmish && !form.PressMelee ||
             form.Opener?.Id is "ActionXenoVomitBile" or "ActionXenoToxicSpit" or "ActionXenoVenatorCorrosiveSpit" or
                 "ActionXenoDeployTraps" or "ActionXenoSpit" ||
             brain.BrokePair && form.Preparation?.Id == "ActionXenoSpikeShield" ||
             form.Attacks.ContainsKey("CMUActionXenoBullGore")) &&
            _melee.TryGetWeapon(uid, out _, out var weapon))
        {
            var speed = MathF.Max(0.5f, Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed);
            var cooldown = (float)(weapon.NextAttack - now).TotalSeconds;
            if (CrossPursuit(uid, brain, enemy, velocity, reach, cooldown, speed, now, HasComp<StunnedComponent>(target)))
            {
                var review = now + _time.TickPeriod * 2;
                if (brain.NextThink > review) brain.NextThink = review;
                return;
            }
        }
        if (brain.CombatPosition is {} current && now < brain.NextPositionReview &&
            current.IsValid(EntityManager) && (!evade || !here.InRange(_xform.ToMapCoordinates(current), 0.4f)) &&
            (ranged || _xform.ToMapCoordinates(current).InRange(enemy, reach)))
        {
            Move(uid, current, 0.15f, immediate: brain.TackleTarget != null && CanCutAcross(uid));
            return;
        }
        var sidestep = evade && (gap <= reach + 0.25f || ranged && MathF.Abs(gap - firingDistance) < 1.5f);
        brain.NextPositionReview = now + TimeSpan.FromSeconds(sidestep ? 0.20 : !ranged && brain.SupportingMarine != null ? 0.12 : 0.22);
        if (sidestep && (brain.TackleTarget != null || brain.BrokePair && !ranged))
        {
            brain.NextPositionReview = now + _time.TickPeriod * 5;
            if (brain.NextThink > brain.NextPositionReview)
                brain.NextThink = brain.NextPositionReview;
        }
        brain.CombatPosition = null;
        var forward = Bearing(delta);
        if (forward == Vector2.Zero) forward = Vector2.UnitX;
        var side = new Vector2(-forward.Y, forward.X);
        // When a pursuer reaches a ranged caste, keep the free claw hit within reach while
        // changing sides. Trying to recover the full firing distance can cost a whole exchange.
        var close = ranged && gap <= reach + 0.25f;
        var radius = ranged && !close ? firingDistance * 0.85f : MathF.Max(0.45f, reach * 0.70f);
        var sprint = MathF.Max(1, Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed);
        var stride = Math.Clamp(sprint * 0.22f, 0.85f, 1.65f);
        var currentVelocity = _physics.GetMapLinearVelocity(uid);
        // A prone, stunned focus can't track us. Use the other marine
        // as the reference for evasion while staying within claw reach.
        var singleLane = sidestep && brain.SupportingMarine != null && HasComp<StunnedComponent>(target);
        var laneDirection = singleLane ? Bearing(here.Position - brain.SupportPosition.Position) : Bearing(delta);
        var dodgeBoth = sidestep && !singleLane && brain.SupportingMarine != null &&
            TryComp<CMUCasteCombatComponent>(uid, out var kit) &&
            (kit.HomeAction?.Id is "ActionXenoResinHole" or "ActionXenoGenerateEggs" ||
                kit.Opener?.Id == "ActionXenoRapture");
        // A retreating lead can open a gap during the next step. Aim inside
        // disarm range and follow their movement instead of circling behind.
        var chasing = brain.TackleTarget == target && gap > reach * 0.8f &&
                      Vector2.Dot(velocity, forward) < -0.6f;
        if (chasing)
            radius = MathF.Min(radius, 0.55f);
        var lead = velocity * Math.Clamp((gap - radius) / sprint, chasing ? 0.15f : 0.06f, 0.24f);
        var predicted = enemy.Offset(lead);
        var best = float.PositiveInfinity;
        var local = _xform.GetMoverCoordinates(uid);
        var posts = NearbyPosts(uid, local);
        var anchor = local.EntityId;
        for (var i = 0; i < 16; i++)
        {
            var theta = i * MathF.Tau / 16;
            var point = enemy.Offset(lead + (forward * MathF.Cos(theta) + side * MathF.Sin(theta)) * radius);
            var travel = Vector2.Distance(here.Position, point.Position);
            var cost = travel + (travel < 0.25f ? -0.45f : 0);
            if (sidestep && !chasing)
            {
                // Cut across the pursuer during the cooldown and reward changes of direction.
                var step = point.Position - here.Position;
                var across = step - laneDirection * Vector2.Dot(step, laneDirection);
                // A step along the line of pursuit offers almost no protection. Reward
                // lateral acceleration even when the other marine has already gone down.
                var projected = here.Position + currentVelocity * 0.20f;
                cost = MathF.Abs(travel - stride) + 3f * MathF.Max(0, 0.85f - across.Length());
                cost += 2f * MathF.Max(0, stride - Vector2.Distance(projected, point.Position));
                cost += MathF.Max(0, Vector2.Dot(brain.LastSidestep, step));
                if (singleLane)
                {
                    var change = point.Position - projected;
                    var lateral = change - laneDirection * Vector2.Dot(change, laneDirection);
                    cost += 2f * MathF.Max(0, stride - lateral.Length());
                }
            }
            if (brain.SupportingMarine != null)
            {
                var partner = brain.SupportPosition;
                if (CoverAt(partner, point) < 3)
                {
                    cost += sidestep ? 2.4f : ranged ? 3.6f : 5f;
                    if (sidestep && !singleLane)
                    {
                        // A dodge across one line can be straight toward the other.
                        // Prefer a step with lateral motion relative to both.
                        var lane = Bearing(here.Position - partner.Position);
                        var step = point.Position - here.Position;
                        cost += MathF.Max(0, 0.85f - (step - lane * Vector2.Dot(step, lane)).Length());
                    if (dodgeBoth)
                    {
                        // Measure the change the two observers will see, not
                        // just the endpoint. A long step toward the partner
                        // can still be easy to track even if it crosses the lead.
                        var move = Bearing(step) * MathF.Min(travel, sprint * 0.2f);
                        var change = move - currentVelocity * 0.2f;
                        var first = (change - laneDirection * Vector2.Dot(change, laneDirection)).Length();
                        var second = (change - lane * Vector2.Dot(change, lane)).Length();
                        cost += 4 * MathF.Max(0, 0.85f - MathF.Min(first, second));
                    }
                    }
                }
                var halfway = here.Offset((point.Position - here.Position) * 0.5f);
                if (CoverAt(partner, halfway) < 3)
                    cost += 0.8f;
            }
            var destination = _xform.ToCoordinates(anchor, point);
            if (!chasing) cost += Crowding(posts, destination.Position) * .5f;
            if (cost >= best || !_steering.CanMoveStraightTo(uid, point) ||
                !_interaction.InRangeUnobstructed(point, enemy, radius + 1.5f, predicate: e => e == uid || e == target))
                continue;
            if (_path.GetPoly(destination) is not {} floor || !floor.IsValid()) continue;
            best = cost;
            brain.CombatPosition = destination;
        }
        if (brain.CombatPosition is {} goal)
        {
            if (evade && !sidestep && gap > radius + 2.25f && TryCrossApproach(uid, brain, here, goal, enemy, now))
                return;
            if (sidestep)
                brain.LastSidestep = Bearing(_xform.ToMapCoordinates(goal).Position - here.Position);
            Move(uid, goal, 0.15f, immediate: brain.TackleTarget != null && CanCutAcross(uid));
        }
        else if (gap > radius)
            Move(uid, new EntityCoordinates(target, Vector2.Zero), radius);
        else
            _steering.Unregister(uid);
    }

    // Estimate the portion of our movement a pursuer could still be
    // following. The more distant marine sees the same turn, but the
    // xeno has more time to leave that course before the shot arrives.
    private readonly record struct PursuitLine(Vector2 Early, Vector2 Late)
    {
        public static PursuitLine Estimate(CMURunnerCombatComponent brain, MapCoordinates here,
            Vector2 observer, Vector2 motion, TimeSpan now, float speed, float duration, bool adjustForDistance = true)
        {
            var lag = 0.18f;
            if (adjustForDistance)
                lag += MathF.Min(0.1f, Vector2.Distance(here.Position, observer) * 0.016f);
            Vector2 Project(float horizon)
            {
                var elapsed = MathF.Max(lag - horizon, 0);
                var oldest = elapsed + (adjustForDistance ? 0.115f : 0.14f);
                var previous = here.Position;
                var previousAge = -1f;
                foreach (var (time, point) in brain.RecentMovement)
                {
                    if (point.MapId != here.MapId) continue;
                    var age = (float)(now - time).TotalSeconds;
                    if (age > oldest) continue;
                    if (previousAge < 0)
                    {
                        previousAge = age;
                        previous = point.Position;
                        continue;
                    }
                    if (adjustForDistance)
                    {
                        if (age > elapsed + 0.015f) continue;
                    }
                    else
                    {
                        if (age < elapsed) break;
                        if (previousAge - age < 0.09f) continue;
                    }
                    if (previousAge - age < 0.06f) break;
                    var velocity = (point.Position - previous) / (previousAge - age);
                    if (velocity.LengthSquared() > speed * speed * 2.25f) break;
                    return point.Position + velocity * (horizon + age);
                }
                return here.Position + motion * horizon;
            }
            return new PursuitLine(Project(duration * 0.5f), Project(duration));
        }
    }

    // The Lesser has a longer opening cut and needs too many disarms
    // for the other builders' control sequence.
    private static bool UsesTailApproach(CMUCasteCombatComponent? kit) =>
        kit is { Stance: CasteStance.DefendWeeds, Opener: null } &&
        kit.Preparation?.Id != "ActionLesserDronePlantWeeds" ||
        kit?.Preparation?.Id == "CMUActionXenoGamble";

    // Evaluate the next stride from the current position. Once the lead
    // falls the surviving marine is the only reference for evasion.
    private bool CrossPursuit(EntityUid uid, CMURunnerCombatComponent brain, MapCoordinates enemy,
        Vector2 velocity, float reach, float swing, float speed, TimeSpan now, bool stunned = false, bool passing = false,
        MapCoordinates? alternate = null)
    {
        var here = _xform.GetMapCoordinates(uid);
        TryComp<CMUCasteCombatComponent>(uid, out var caste);
        var lesser = caste?.Preparation?.Id == "ActionLesserDronePlantWeeds";
        var reaper = caste?.Opener?.Id == "ActionXenoRapture";
        var heatshield = caste?.Opener?.Id == "ActionXenoVomitBile";
        var closeFighter = heatshield || caste?.Opener?.Id is "ActionXenoAcidBall" or
            "ActionXenoDeployTraps" or "ActionXenoLunge" or
            "ActionXenoTremor" or "ActionXenoSpit" ||
            brain.BrokePair && (caste?.Opener?.Id == "ActionXenoVenatorCorrosiveSpit" ||
                caste?.Preparation?.Id == "ActionXenoSpikeShield" ||
                caste?.Attacks.ContainsKey("CMUActionXenoBullGore") == true);
        var tailApproach = UsesTailApproach(caste);
        var runner = !passing && caste == null && IsRunner(uid);
        var defender = caste?.Opener?.Id == "ActionXenoHeadbutt";
        var finishStride = !passing &&
                           (runner || defender || lesser || reaper || closeFighter || tailApproach || IsAcider(uid));
        var partner = alternate ?? (brain.SupportingMarine == null ? enemy : brain.SupportPosition);
        var toLead = enemy.Position - here.Position;
        var gap = toLead.Length();
        // Keep the short cut through the end of a swing cooldown.
        // The caller still tests attack reach on every decision.
        if (brain.CombatPosition is {} current && now < brain.NextPositionReview &&
            current.IsValid(EntityManager) && !here.InRange(_xform.ToMapCoordinates(current), 0.3f) &&
            (finishStride || swing > 0.1f || gap > reach + 0.5f || _xform.ToMapCoordinates(current).InRange(enemy, reach)))
        {
            if (brain.NextThink > brain.NextPositionReview)
                brain.NextThink = brain.NextPositionReview;
            Move(uid, current, 0.1f, immediate: true);
            return true;
        }

        // A known partner can move between scans. Refresh the bearing
        // for the next cut only while we can still see that marine.
        if (alternate == null && brain.SupportingMarine is {} known &&
            (finishStride || caste?.Attacks.ContainsKey("CMUActionXenoBullGore") == true))
        {
            var position = _xform.GetMapCoordinates(known);
            if (here.InRange(position, 7) && _examine.InRangeUnOccluded(here, position, 7, null))
                partner = position;
        }

        var forward = Bearing(toLead);
        var lateral = new Vector2(-forward.Y, forward.X);
        var other = Bearing(partner.Position - here.Position);
        var across = new Vector2(-other.Y, other.X);
        var motion = _physics.GetMapLinearVelocity(uid);
        // Cover roughly one body width per turn. Review the next turn
        // before the steering system slows down at the end of this one.
        // A passing strike or a snare setup needs a longer stride through
        // the lane. Only tighten the turn for repeated contact attacks.
        var runnerContact = runner || !passing && caste?.Stance == CasteStance.Skirmish && IsAcider(uid);
        var alchemist = caste?.Preparation?.Id == "ActionXenoProduceChemical";
        var tailContact = !passing && (lesser || alchemist || tailApproach);
        var lightContact = runnerContact || tailContact || finishStride;
        // A Lesser needs room to turn before the first tail hit. Once
        // contact is established it can make longer cuts to follow a retreat.
        var approaching = lesser && brain.LastClaw == null;
        var entering = tailContact && !brain.BrokePair && gap > (approaching ? 3.5f : 2.65f);
        var width = speed < 3.75f ? 0.74f : 0.6f;
        var sprint = speed > 8 && !passing;
        var seconds = passing ? Math.Clamp(speed * 0.17f, 0.55f, 1.35f) / speed :
            Math.Clamp(width / speed, sprint ? 0.1f : 0.13f, 0.22f);
        // Choose a turn the physics loop can execute. A four-tick stride
        // must not be extrapolated for four ticks and held for six.
        var ticks = Math.Max(1, (int)Math.Round(seconds / _time.TickPeriod.TotalSeconds));
        // Review again after a short cut while claws or disarms recover.
        if (lightContact)
            ticks = Math.Max(1, (int)Math.Round(0.13 / _time.TickPeriod.TotalSeconds));
        // Make the opening cut long enough to change the approach angle.
        // Slower forms need to turn back toward contact sooner.
        if (entering)
            ticks = Math.Max(1, (int)Math.Round((approaching ? 0.20 : lesser ? 0.23 : 0.17) / _time.TickPeriod.TotalSeconds));
        var period = _time.TickPeriod * ticks;
        var duration = (float)period.TotalSeconds;
        // A reversing Runner spends part of the stride changing direction.
        // A full-speed projection takes it past its next contact point.
        // The Runner can carry more speed across two lanes than when
        // reversing around one pursuer after a pounce.
        var stride = speed * duration * (runner ? brain.BrokePair ? 0.72f : 0.84f : 1f);
        var next = enemy.Position + velocity * duration;
        var projected = here.Position + motion * duration;
        // A body-width turn at a steady pace can use a single course
        // for both pursuers. For a long turn or a fast cut the difference
        // in their distances can shift a crossing into the next stride.
        var favorSidestep = caste?.Preparation?.Id == "ActionXenoStoreAcid" ||
            heatshield ||
            brain.BrokePair && !passing && (brain.TackleTarget != null || brain.Decision == RunnerDecision.ClosingToStrike) &&
            (caste?.Preparation?.Id == "CMUActionXenoGamble" || caste?.HomeAction?.Id == "ActionXenoResinWalker" ||
             TryComp<CMULurkerCombatComponent>(uid, out var lurker) && !lurker.Vampire);
        var separate = lightContact || !sprint && (favorSidestep || duration >= 0.18f || stride > 0.65f);
        var rear = PursuitLine.Estimate(brain, here, partner.Position, motion, now, speed, duration, separate);
        var watchLead = !stunned && brain.SupportingMarine != null;
        var lead = watchLead && (separate || lesser)
            ? PursuitLine.Estimate(brain, here, enemy.Position, motion, now, speed, duration) : rear;
        var closing = gap > reach + 0.25f;
        // A counter has to reach disarm range before the incoming damage
        // estimate expires. A nearly sideways step can reduce the gap by
        // a few pixels every turn without ever reaching the pursuer.
        var counter = brain.BrokePair && !passing && gap > reach && !stunned;
        // During recovery, spend the spare time crossing the pursuer's
        // path. Resume closing when the remaining approach needs it.
        var retreatSpeed = Vector2.Dot(velocity, forward);
        // A Lesser can't afford to follow a backpedaling marine straight
        // down an open lane. Leave room for a cut even if the next swipe
        // has to wait until the target slows down.
        var backingAway = lesser && retreatSpeed > 0.8f;
        var approach = backingAway ? speed : MathF.Max(0, speed - retreatSpeed);
        var recoveryDistance = MathF.Max(0, swing - duration) * approach;
        var catchRange = reach + (lightContact ? recoveryDistance * 0.45f : MathF.Min(1.25f, recoveryDistance * 0.7f));
        var canWait = swing > duration && (lightContact ? gap < reach + 0.75f :
            (brain.BrokePair || favorSidestep) && !passing && (!stunned || favorSidestep) && gap <= catchRange);
        // Against a stationary guard, two alternating cuts can cancel
        // almost all forward travel. Close decisively for the first claw.
        var closeOnGuard = lesser && brain.LastClaw == null && gap > reach && !canWait &&
                           velocity.LengthSquared() < 0.16f && motion.LengthSquared() > 0.16f;
        // A Hivelord can keep Resin Walker's speed for the next turn
        // by fighting on the weeds it established at contact.
        var holdWeeds = !closing && TryComp<CMUCasteCombatComponent>(uid, out var kit) &&
                        kit.StartedResinWalker && kit.WeedAnchor != null;
        var best = float.PositiveInfinity;
        EntityCoordinates? goal = null;
        var local = _xform.GetMoverCoordinates(uid);
        var posts = NearbyPosts(uid, local);
        var grid = local.EntityId;
        for (var i = 0; i < 24; i++)
        {
            var angle = i * MathF.Tau / 24;
            var direction = forward * MathF.Cos(angle) + lateral * MathF.Sin(angle);
            var step = stride * direction;
            var landing = here.Position + step;
            var distance = Vector2.Distance(next, landing);
            var reachable = canWait && distance <= catchRange;
            if (closing && distance >= gap && !reachable || distance < 0.5f ||
                Vector2.DistanceSquared(landing, partner.Position) < 0.5f)
                continue;
            if ((counter || closeOnGuard) && !reachable && distance > reach - 0.06f && Vector2.Dot(direction, forward) < 0.6f)
                continue;

            // Score displacement from the continuation of our previous
            // motion as seen by each active shooter. A reversal directly
            // toward a marine barely changes its view of us.
            var change = landing - projected;
            var first = passing ? MathF.Abs(Vector2.Dot(lateral, change)) : LateralShift(enemy.Position, projected, change);
            var second = passing ? MathF.Abs(Vector2.Dot(across, change)) : LateralShift(partner.Position, projected, change);
            var shift = stunned ? second : MathF.Min(first, second);
            // At Runner speed a single turn already spans a tile. Keep
            // the exit clear instead of reversing in the middle of it.
            if (sprint && rear.Late != projected)
            {
                var exit = LateralShift(partner.Position, rear.Late, landing - rear.Late);
                if (watchLead)
                    exit = MathF.Min(exit, LateralShift(enemy.Position, lead.Late, landing - lead.Late));
                shift = 0.45f * shift + 0.55f * MathF.Min(stride * 1.6f, exit);
            }
            var cost = passing ? 4f * MathF.Max(0, 0.86f - shift) : 6f * MathF.Max(0, stride * 1.8f - shift);
            if (lightContact || !sprint && (!passing || reach < 3))
            {
                var middle = here.Position + step * 0.5f;
                var risk = CrossingRisk(partner.Position, rear.Early, rear.Late, middle, landing);
                // A Lesser can survive very few hits. When the wounded
                // lead retreats, keep cutting across the partner's view.
                if (lesser && !entering && watchLead)
                    risk += 0.55f * MathF.Max(0, stride - MathF.Abs(Vector2.Dot(across, step)));
                if (watchLead)
                    risk += CrossingRisk(enemy.Position, lead.Early, lead.Late, middle, landing);
                cost = lightContact ? 1.7f * MathF.Max(0, stride * 1.8f - shift) + 8 * risk :
                    separate ? 0.18f * cost + 6 * risk : 0.32f * cost + 4 * risk;
            }
            if (lightContact)
            {
                // Light castes can only take a handful of hits. Allow a wide
                // cut on cooldown, then turn back in time for the swipe.
                var late = swing <= duration ? (backingAway ? 5 : 12) : (backingAway ? 1 : 2);
                cost += late * MathF.Max(0, distance - (canWait ? catchRange : reach) + 0.075f);
                cost += (canWait ? 0.08f : 0.75f) * MathF.Abs(distance - reach * 0.8f);
                if (tailContact)
                {
                    var side = MathF.Abs(Vector2.Dot(across, step));
                    if (watchLead)
                        side = MathF.Min(side, MathF.Abs(Vector2.Dot(lateral, step)));
                    if (entering)
                    {
                        // Advance diagonally instead of beelining for
                        // melee range before a tail attack is possible.
                        cost = 0.25f * cost + 5 * (stride - side) +
                               7 * MathF.Max(0, distance - gap + stride * (approaching ? 0.33f : 0.46f)) +
                               2.3f * MathF.Max(0, 1.75f * stride - shift);
                    }
                    else
                    {
                        cost += (lesser && !brain.BrokePair ? 3 : 9) * (stride - side);
                        cost += 4 * MathF.Max(0, 0.95f - distance);
                        if (alchemist)
                            cost += 4 * MathF.Max(0, 1.45f - distance);
                    }
                }
            }
            else
            {
                if (stunned)
                    cost += 3f * MathF.Max(0, stride - MathF.Abs(Vector2.Dot(across, step)));
                if (favorSidestep)
                {
                    // If the next swipe isn't ready, use the available time
                    // to clear the lane instead of tracking an exact radius.
                    var lateralStep = MathF.Abs(Vector2.Dot(across, step));
                    if (watchLead)
                        lateralStep = MathF.Min(lateralStep, MathF.Abs(Vector2.Dot(lateral, step)));
                    cost += 4f * (stride - lateralStep);
                }
                cost += (canWait && favorSidestep ? 0.1f : closing ? 1.25f : 0.6f) * MathF.Abs(distance - reach * 0.76f);
                if (!closing || gap <= reach + stride)
                    cost += passing ? (swing < 0.25f ? 4 : 1) * MathF.Max(0, distance - reach) :
                        (swing <= duration ? 14 : 3) * MathF.Max(0, distance - (canWait ? catchRange : reach) + 0.12f);
            }
            // Aim beyond the end of the stride. The Runner's shorter
            // reversal estimate shouldn't make it brake before the turn.
            var point = here.Offset(direction * (stride + (passing ? 0.23f : 0.45f)));
            if (CoverAt(partner, here.Offset(step)) < 3)
                cost += 2f;
            var destination = _xform.ToCoordinates(grid, point);
            cost += Crowding(posts, destination.Position) * .5f;
            if (holdWeeds && cost < best && _weeds.GetWeedsOnFloor(_xform.ToCoordinates(grid, here.Offset(step))) == null)
                cost += 2.5f;
            if (cost >= best || _path.GetPoly(destination) is not {} floor || !floor.IsValid() ||
                !_steering.CanMoveStraightTo(uid, point))
                continue;

            goal = destination;
            best = cost;
        }

        if (goal == null)
            return false;
        brain.CombatPosition = goal;
        brain.NextPositionReview = now + period;
        Move(uid, goal.Value, 0.1f, immediate: true);
        return true;
    }

    // Score the whole turn. If the bearing error changes sign, the
    // pursuer's old line crosses our body even if the endpoint is safe.
    private static float CrossingRisk(Vector2 observer, Vector2 early, Vector2 late, Vector2 middle, Vector2 landing)
    {
        var first = Bearing(early - observer);
        var second = Bearing(late - observer);
        var a = first.X * (middle.Y - early.Y) - first.Y * (middle.X - early.X);
        var b = second.X * (landing.Y - late.Y) - second.Y * (landing.X - late.X);
        return MathF.Max(0, 0.55f - MathF.Abs(a)) + MathF.Max(0, 0.55f - MathF.Abs(b)) +
               (a * b < 0 ? 0.25f : 0);
    }

    private static float LateralShift(Vector2 observer, Vector2 projected, Vector2 change)
    {
        var lane = Bearing(projected - observer);
        return MathF.Abs(lane.X * change.Y - lane.Y * change.X);
    }

    // A slower caste needs a longer bend to get across the pursuer's path.
    private bool CanCutAcross(EntityUid uid) => Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed >= 4;

    private bool TryCrossApproach(EntityUid uid, CMURunnerCombatComponent brain, MapCoordinates here,
        EntityCoordinates goal, MapCoordinates enemy, TimeSpan now)
    {
        var finish = _xform.ToMapCoordinates(goal);
        var delta = finish.Position - here.Position;
        var length = delta.Length();
        if (length < 2.5f) return false;
        var forward = delta / length;
        var side = new Vector2(-forward.Y, forward.X);
        var best = float.NegativeInfinity;
        EntityCoordinates? next = null;
        var turn = Vector2.Zero;
        // Refresh from actual motion and observed sightlines. Discard a lateral step if it
        // gives the other marine a shot, loses reach or forces a long detour around geometry.
        for (var sign = -1; sign <= 1; sign += 2)
        {
            var step = forward * MathF.Min(1.8f, length * 0.5f) + side * sign * 0.85f;
            var point = here.Offset(step);
            var candidate = _xform.ToCoordinates(goal.EntityId, point);
            if (_path.GetPoly(candidate) is not {} floor || !floor.IsValid() ||
                !_steering.CanMoveStraightTo(uid, point) ||
                CoverAt(point, enemy) > 0) continue;
            var value = -Vector2.Dot(brain.LastSidestep, side * sign);
            if (brain.SupportingMarine != null)
            {
                var source = brain.SupportPosition;
                if (CoverAt(source, point) == 3)
                    value += 3;
                else if (CoverAt(source, here) == 3)
                    continue;
            }
            if (value <= best) continue;
            best = value;
            next = candidate;
            turn = side * sign;
        }
        if (next is not {} bend) return false;
        brain.LastSidestep = turn;
        brain.CombatPosition = bend;
        brain.NextPositionReview = now + TimeSpan.FromSeconds(0.21);
        Move(uid, bend, 0.15f);
        return true;
    }

    private void CloseToContact(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target, Vector2 velocity, float stopRange)
    {
        var here = _xform.GetMapCoordinates(uid);
        var there = _xform.GetMapCoordinates(target);
        var toTarget = there.Position - here.Position;
        var distance = toTarget.Length();
        if (stopRange <= 1.8f && distance > stopRange + 0.7f && (brain.SupportingMarine != null || velocity.LengthSquared() > 0.6f))
        {
            var forward = Bearing(toTarget);
            var side = new Vector2(-forward.Y, forward.X);
            var sprint = Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed;
            var lead = velocity * Math.Clamp((distance - stopRange) / MathF.Max(1, sprint), 0, 0.35f);
            var radius = Math.Clamp(stopRange, 0.55f, 1.25f);
            var intercept = there.Offset(lead - forward * radius * 0.55f);
            var bestScore = float.NegativeInfinity;
            MapCoordinates? best = null;
            for (var sign = -1; sign <= 1; sign += 2)
            {
                var point = intercept.Offset(sign * side * radius * 0.75f);
                if (!_steering.CanMoveStraightTo(uid, point)) continue;
                var approach = point.Position - here.Position;
                var score = -approach.Length() + Vector2.Dot(Bearing(velocity), side * sign) * 0.5f;
                if (brain.SupportingMarine != null)
                {
                    var mid = here.Offset(approach * 0.5f);
                    score += CoverAt(brain.SupportPosition, mid) + CoverAt(brain.SupportPosition, point);
                }
                if (score <= bestScore) continue;
                bestScore = score;
                best = point;
            }
            if (best is {} opening)
            {
                Move(uid, _xform.ToCoordinates(_xform.GetMoverCoordinates(uid).EntityId, opening), 0.18f);
                return;
            }
        }
        Move(uid, new EntityCoordinates(target, Vector2.Zero), stopRange);
    }

    private bool TryDirectEngagement(EntityUid uid, CMURunnerCombatComponent brain, EntityUid marine,
        Vector2 offset, Vector2 marineVelocity, TimeSpan now)
    {
        var committedPass = brain.Exchange is ExchangeDecision.Continue or ExchangeDecision.Finish;
        if (now < brain.NextDirectApproach || !committedPass && (now < brain.NextCounter || brain.TookHit) ||
            !_melee.TryGetWeapon(uid, out var weaponId, out var weapon))
            return false;

        var committed = brain.Decision == RunnerDecision.ClosingToStrike;
        var distance = offset.Length();
        var bearing = Bearing(offset);
        var aim = Vector2.Dot(brain.LastSeenFacing, bearing);
        if (distance < 3f && now < brain.CounterWindowUntil && Vector2.Dot(marineVelocity, bearing) > 1.2f)
            return false;
        var hurt = _damage.GetTotalDamage(uid).Float() >= brain.ShortPassDamage;
        TryComp<CMUCasteCombatComponent>(uid, out var kit);
        var press = !hurt && kit?.PressMelee == true;
        var sameSide = Vector2.Dot(brain.LastAttackBearing, bearing) > 0.55f;
        // Don't turn a short pass into repeated trades down the same defended lane.
        if (!committedPass && (hurt && brain.NeedsNewApproach || !press && sameSide && aim > 0.55f && marineVelocity.LengthSquared() < 1))
            return false;

        var sprint = Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed;
        var closingSpeed = MathF.Max(0.5f, sprint + Vector2.Dot(marineVelocity, bearing));
        var reach = _range.GetUserLightAttackRange(uid, marine, weapon);
        var walk = MathF.Max(0, distance - reach);
        var timeToClaw = MathF.Max(walk / closingSpeed, (float) (weapon.NextAttack - now).TotalSeconds);
        var timeToLeap = float.PositiveInfinity;
        var leapWalk = 0f;
        if (distance > reach && TryComp<XenoLeapComponent>(uid, out var leap) && leap.Strength > 0 &&
            ReadyLeap(uid) != null && HasPounceLane(uid, marine))
        {
            var range = (float) leap.Range;
            leapWalk = MathF.Max(0, distance - range);
            timeToLeap = leapWalk / closingSpeed + MathF.Min(distance, range) / leap.Strength;
        }
        var useLeap = timeToLeap < timeToClaw;
        var eta = useLeap ? timeToLeap : timeToClaw;
        var step = useLeap ? leapWalk : walk;
        if (kit != null && now >= kit.NextAbility)
        {
            foreach (var (action, range) in kit.Attacks)
            {
                // Already-in-range actions had their native target check earlier this tick.
                var approach = distance - range + 0.15f;
                if (distance <= range || approach / closingSpeed >= eta || ReadyAction(uid, action) == null)
                    continue;
                step = approach;
                eta = step / closingSpeed;
            }
        }
        var budget = 1.35f - MathF.Max(0, aim) * 0.80f + (committed ? 0.18f : 0f);
        if (press)
            budget += 1.15f;
        else if (!hurt && kit != null && brain.LastAttackBearing == Vector2.Zero)
            budget += 0.65f;
        if (hurt) budget *= 0.55f;
        if (eta > budget || step > 0 &&
            !_steering.CanMoveStraightTo(uid, _xform.GetMapCoordinates(uid).Offset(-bearing * (step + 0.05f))))
            return false;

        if (step <= 0)
        {
            if (useLeap)
                return Launch(uid, brain, marine, offset, false);
            StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
            brain.NeedsNewApproach = false;
            brain.PassBearing = bearing;
            if (weapon.NextAttack <= now)
                Slash(uid, brain, marine, weaponId, weapon);
            return true;
        }

        if (!committed)
        {
            StartAttackManeuver(uid, brain, RunnerDecision.ClosingToStrike);
            brain.BestWaypointDistance = distance;
            brain.ProgressDeadline = now + TimeSpan.FromSeconds(0.55);
            brain.ReassessAt = now + TimeSpan.FromSeconds(budget + 0.35f);
        }
        if (distance + 0.15f < brain.BestWaypointDistance)
        {
            brain.BestWaypointDistance = distance;
            brain.ProgressDeadline = now + TimeSpan.FromSeconds(0.55);
        }
        if (now >= brain.ProgressDeadline || now >= brain.ReassessAt)
        {
            brain.NextDirectApproach = now + TimeSpan.FromSeconds(1);
            return false;
        }
        CloseToContact(uid, brain, marine, marineVelocity, MathF.Max(0.1f, distance - step - 0.15f));
        return true;
    }

    // Search reachable floor around the last actual sighting. No live target position is available here.
    private void Investigate(EntityUid uid, CMURunnerCombatComponent brain, EntityCoordinates origin, TimeSpan now)
    {
        var here = _xform.GetMoverCoordinates(uid);
        if (!origin.IsValid(EntityManager) || _xform.GetMapCoordinates(uid).MapId != _xform.ToMapCoordinates(origin).MapId)
        {
            Stop(uid, brain);
            return;
        }
        if (brain.SearchGoal is {} goal)
        {
            var remaining = Vector2.Distance(_xform.ToMapCoordinates(here).Position, _xform.ToMapCoordinates(goal).Position);
            if (remaining + 0.2f < brain.BestWaypointDistance)
            {
                brain.BestWaypointDistance = remaining;
                brain.ProgressDeadline = now + TimeSpan.FromSeconds(1.2);
            }
            if (remaining > 0.7f && now < brain.ProgressDeadline)
                return;
            brain.Searched.Enqueue(goal);
            if (brain.Searched.Count > 5) brain.Searched.Dequeue();
        }
        var (layer, mask) = _physics.GetHardCollision(uid);
        var center = _xform.ToCoordinates(here.EntityId, _xform.ToMapCoordinates(origin)).Position;
        var bestScore = float.NegativeInfinity;
        EntityCoordinates? best = null;
        foreach (var (poly, cost) in ReachableFloor(here, layer, mask))
        {
            var point = poly.Coordinates;
            var travel = Vector2.Distance(point.Position, here.Position);
            if (travel < 2 || poly.Box.Width < 0.45f || poly.Box.Height < 0.45f)
                continue;
            var novelty = 6f;
            foreach (var visited in brain.Searched)
                novelty = MathF.Min(novelty, Vector2.Distance(point.Position, visited.Position));
            var score = novelty - Vector2.Distance(center, point.Position) * 0.65f - cost * 0.15f;
            if (score <= bestScore) continue;
            bestScore = score;
            best = point;
        }
        brain.Decision = RunnerDecision.Investigating;
        brain.SearchGoal = best;
        if (best is not {} next)
        {
            _steering.Unregister(uid);
            brain.NextThink = now + TimeSpan.FromSeconds(0.5);
            return;
        }
        brain.BestWaypointDistance = float.PositiveInfinity;
        brain.ProgressDeadline = now + TimeSpan.FromSeconds(1.2);
        Move(uid, next, 0.5f);
    }
}
