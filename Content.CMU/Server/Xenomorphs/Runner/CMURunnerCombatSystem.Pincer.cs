using System.Numerics;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Lunge;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared.Movement.Components;
using Content.Shared.Stunnable;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

// A short, local agreement between two melee fighters. Each keeps its
// original recovery partner and can still abandon the pass independently.
public sealed class CastePincer(EntityUid first, EntityUid second, EntityUid target,
    EntityCoordinates sighting, EntityCoordinates left, EntityCoordinates right, TimeSpan deadline)
{
    public readonly EntityUid First = first, Second = second, Target = target;
    public readonly EntityCoordinates Sighting = sighting;
    public readonly TimeSpan Deadline = deadline;
    public EntityCoordinates Lane(EntityUid id) => id == First ? left : right;
    public EntityUid Other(EntityUid id) => id == First ? Second : First;
}

public sealed partial class CMURunnerCombatSystem
{
    private void CancelPincer(CMUCasteCoordinationComponent member)
    {
        if (member.Pincer is not {} plan) return;
        foreach (var id in new[] { plan.First, plan.Second })
        {
            if (!TryComp<CMUCasteCoordinationComponent>(id, out var mate) || mate.Pincer != plan) continue;
            mate.Pincer = null;
            if (!TryComp<CMURunnerCombatComponent>(id, out var brain) ||
                brain.Decision != RunnerDecision.Flanking) continue;
            _steering.Unregister(id);
            brain.NextThink = _time.CurTime;
        }
    }

    private const string PincerMove = "Split the approach with a second melee attacker";

    private bool IsFrontliner(EntityUid id) =>
        TryComp<CMUCasteCombatComponent>(id, out var kit) &&
        kit.Opener?.Id is "ActionXenoLunge" or "ActionXenoScissorCut";

    // A Warrior is thrown by Lunge. It does not acquire XenoLeaping,
    // and its opener is on cooldown by the time the next NPC thinks.
    private bool LungingAt(EntityUid warrior, EntityUid target) =>
        HasComp<XenoActiveLungeComponent>(warrior) &&
        TryComp<CMURunnerCombatComponent>(warrior, out var plan) && plan.Target == target &&
        !plan.Disengaging && HasPounceLane(warrior, target);

    // Spread on the way to a reported corner before exposing either
    // fighter. Use only the shared report while the rifle is out of sight.
    private bool StageSeparateLanes(EntityUid uid, CMURunnerCombatComponent brain, CasteStrike strike,
        EntityCoordinates here, EntityCoordinates ally, TimeSpan now)
    {
        var delta = strike.Report.Position - here.Position;
        if (delta.LengthSquared() is < 25 or > 169 || brain.TookHit || brain.Disengaging ||
            now - strike.Started > TimeSpan.FromSeconds(3) || !IsFrontliner(uid) ||
            !IsFrontliner(strike.Partner(uid)) || Vector2.DistanceSquared(here.Position, ally.Position) > 16 ||
            !HasBallisticCover(_xform.ToMapCoordinates(strike.Report), _xform.ToMapCoordinates(here)))
            return false;
        var forward = Bearing(delta);
        var side = new Vector2(-forward.Y, forward.X) * (uid == strike.Lead ? 1 : -1);
        var spread = Vector2.Dot(here.Position - ally.Position, side);
        var step = here.Offset(forward * 1.6f + side * Math.Clamp(1.3f - spread * 0.5f, 0, 1.3f));
        var (layer, mask) = _physics.GetHardCollision(uid);
        if (!HasBallisticCover(_xform.ToMapCoordinates(strike.Report), _xform.ToMapCoordinates(step)) ||
            !ClearReturnStep(uid, here, step, layer, mask)) return false;
        Move(uid, step, 0.1f, immediate: true);
        brain.Decision = RunnerDecision.AdvancingTogether;
        brain.PlanReason = "Spread behind cover before rounding the corner";
        return true;
    }

    private bool FrontReady(EntityUid id, CMUCasteCoordinationComponent member, CMURunnerCombatComponent brain) =>
        member.Nest != null && !member.Withdrawing && !member.BreakApproach && member.Finish == null &&
        member.Opening == null && member.PassContacts == 0 && !brain.Disengaging && brain.EscapePoint == null &&
        brain.TackleTarget == null && AvailableFighter(id, member, member.Nest) &&
        !HasComp<XenoRestingComponent>(id) && !HasComp<XenoLeapingComponent>(id) && !HasComp<XenoActiveLungeComponent>(id) &&
        !_flames.IsOnFire(id) && (member.Strike == null || HasBackup(id, member.Strike));

    private bool CoordinateFront(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent member, TimeSpan now)
    {
        if (member.Nest == null || member.Builder || !TryComp<CMUCasteCombatComponent>(uid, out var kit))
            return false;
        if (kit.FiringDistance > 0)
        {
            if (now < member.NextScreen || now < member.NextPeel || member.ChargingBall != null ||
                kit.Opener?.Id is not ("ActionXenoSpit" or "ActionXenoAcidBall")) return false;
            member.NextScreen = now + TimeSpan.FromSeconds(0.18);
            return FrontReady(uid, member, brain) && ScreenApproach(uid, member, now);
        }

        if (kit.Opener?.Id is not ("ActionXenoLunge" or "ActionXenoScissorCut")) return false;
        // A bombard order can arrive between the weed and pincer updates,
        // including while this fighter was still finding its first nest.
        if (member.Pincer == null && member.Strike == null && member.Escort == null &&
            member.Guarding == null && now >= member.NextCloud && !brain.TookHit &&
            FrontReady(uid, member, brain) && WoundFraction(uid) <= 0.2f &&
            (brain.Target is not {} pick || !CanPickOff(uid, pick, now)) &&
            RespondToGas(uid, brain, member, _xform.GetMoverCoordinates(uid), now)) return true;
        if (member.Pincer == null)
        {
            if (now < member.NextPincer || (member.Strike?.Focus ?? brain.Target) is not {} contact) return false;
            // Recheck after roughly half a stride. A partner can clear
            // the corner and reach leap range within a single long scan.
            member.NextPincer = now + TimeSpan.FromSeconds(0.12);
            if (!FrontReady(uid, member, brain) || !CanSplit(uid, contact, now)) return false;
            PlanPincer(uid, member, contact, now);
        }
        if (member.Pincer is not {} plan) return false;
        var other = plan.Other(uid);
        var target = plan.Target;
        var here = _xform.GetMoverCoordinates(uid);
        if (now >= plan.Deadline || !FrontReady(uid, member, brain) ||
            !TryComp<CMUCasteCoordinationComponent>(other, out var mate) || mate.Pincer != plan ||
            !TryComp<CMURunnerCombatComponent>(other, out var buddy) || !FrontReady(other, mate, buddy) ||
            !_coordinationHive.FromSameHive(uid, other) || TerminatingOrDeleted(target) || !_mob.IsAlive(target) ||
            !CanHunt(uid, target) || !_interaction.InRangeUnobstructed(uid, target, 10) ||
            plan.Sighting.EntityId != here.EntityId ||
            Vector2.DistanceSquared(plan.Sighting.Position, _xform.GetMoverCoordinates(target).Position) > 2.25f ||
            brain.TookHit && (WoundFraction(uid) > 0.18f ||
                Vector2.DistanceSquared(here.Position, plan.Lane(uid).Position) > 1 &&
                EstimateOpposition(uid, brain, now) >= 3 && !CanStrikeNow(uid, target, now)))
        {
            CancelPincer(member);
            return false;
        }

        brain.Target = target;
        var goal = plan.Lane(uid);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var at = _xform.GetMoverCoordinates(target);
        var approach = here.Position - at.Position;
        var second = _xform.GetMoverCoordinates(other).Position - at.Position;
        // Release both to the native attack evaluator as soon as they
        // have distinct lines, or one can strike now. Never wait in sight.
        if (Vector2.DistanceSquared(goal.Position, here.Position) <= 0.12f ||
            approach.LengthSquared() <= 6.25f || CanPickOff(uid, target, now) ||
            Vector2.Dot(Bearing(approach), Bearing(second)) < 0.72f && CanStrikeNow(uid, target, now))
        {
            member.FocusUntil = mate.FocusUntil = now + TimeSpan.FromSeconds(0.45);
            brain.NextThink = buddy.NextThink = now;
            CancelPincer(member);
            return false;
        }
        if (!ClearReturnStep(uid, here, goal, layer, mask) ||
            HasBallisticCover(_xform.ToMapCoordinates(goal), _xform.ToMapCoordinates(at)))
        {
            CancelPincer(member);
            return false;
        }
        brain.Decision = RunnerDecision.Flanking;
        brain.PlanReason = PincerMove;
        Move(uid, goal, 0.14f, immediate: true);
        return true;
    }

    private bool CanSplit(EntityUid id, EntityUid target, TimeSpan now)
    {
        if (TerminatingOrDeleted(target) || !_mob.IsAlive(target) || !CanHunt(id, target) ||
            !_interaction.InRangeUnobstructed(id, target, 9) || WoundFraction(id) > 0.2f ||
            CanPickOff(id, target, now)) return false;
        var gap = Vector2.Distance(_xform.GetWorldPosition(id), _xform.GetWorldPosition(target));
        return gap > 3.8f && !HasBallisticCover(_xform.GetMapCoordinates(id), _xform.GetMapCoordinates(target));
    }

    private void PlanPincer(EntityUid uid, CMUCasteCoordinationComponent member, EntityUid target, TimeSpan now)
    {
        var here = _xform.GetMoverCoordinates(uid);
        var report = _xform.GetMoverCoordinates(target);
        if (here.EntityId != report.EntityId) return;
        foreach (var friend in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.ToMapCoordinates(here), 7))
        {
            var id = friend.Owner;
            var mate = friend.Comp;
            if (id == uid || mate.Pincer != null || mate.Nest != member.Nest ||
                !_coordinationHive.FromSameHive(uid, id) || !IsFrontliner(id) ||
                !TryComp<CMURunnerCombatComponent>(id, out var buddy) || !FrontReady(id, mate, buddy) ||
                !CanSplit(id, target, now) ||
                buddy.Target is {} urgent && urgent != target && CanStrikeNow(id, urgent, now)) continue;

            var ally = _xform.GetMoverCoordinates(id);
            if (ally.EntityId != here.EntityId) continue;
            var one = here.Position - report.Position;
            var two = ally.Position - report.Position;
            if (Vector2.Dot(Bearing(one), Bearing(two)) < 0.65f) continue;
            var outward = Bearing(Bearing(one) + Bearing(two));
            var side = new Vector2(-outward.Y, outward.X);
            if (Vector2.Dot(one - two, side) < 0) side = -side;
            var rifles = new List<MapCoordinates>();
            foreach (var gun in _lookup.GetEntitiesInRange<MarineComponent>(_xform.ToMapCoordinates(report), 10))
            {
                if (!_mob.IsAlive(gun.Owner) || HasComp<StunnedComponent>(gun.Owner) || !CanHunt(uid, gun.Owner) ||
                    !_interaction.InRangeUnobstructed(uid, gun.Owner, 10) &&
                    !_interaction.InRangeUnobstructed(id, gun.Owner, 10)) continue;
                rifles.Add(_xform.GetMapCoordinates(gun.Owner));
            }

            // Score each fighter's reachable angles independently. A
            // doorway can leave one fighter a straight line and give the
            // other the whole side of the street.
            var left = Angles(uid, here, 1);
            if (left.Count == 0) continue;
            var right = Angles(id, ally, -1);
            var best = float.PositiveInfinity;
            foreach (var first in left)
            foreach (var next in right)
            {
                var separation = first.Radians + next.Radians;
                var wait = MathF.Abs(first.Seconds - next.Seconds);
                // A narrow street can still provide two distinct lanes.
                // Require two tiles of actual separation, and reject two
                // positions lined up along the same firing lane.
                if (separation < 0.55f || wait > 0.52f ||
                    Vector2.DistanceSquared(first.End.Position, next.End.Position) < 4) continue;
                var score = Math.Max(first.Seconds, next.Seconds) + wait +
                            first.Risk + next.Risk - Math.Min(1.4f, separation) * 0.85f;
                if (score >= best) continue;
                best = score;
                var deadline = now + TimeSpan.FromSeconds(Math.Max(first.Seconds, next.Seconds) + 0.24f);
                member.Pincer = mate.Pincer = new CastePincer(uid, id, target, report, first.End, next.End, deadline);
                member.NextPincer = mate.NextPincer = deadline + TimeSpan.FromSeconds(0.65);
            }
            if (member.Pincer != null) return;

            List<(EntityCoordinates End, float Seconds, float Radians, float Risk)> Angles(
                EntityUid fighter, EntityCoordinates start, int sign)
            {
                var result = new List<(EntityCoordinates, float, float, float)>(12);
                if (!_thresholds.TryGetIncapThreshold(fighter, out var hp)) return result;
                var posts = NearbyPosts(fighter, start, fighter == uid ? id : uid);
                var wounds = WoundFraction(fighter);
                var speed = Math.Max(1, Comp<MovementSpeedModifierComponent>(fighter).CurrentSprintSpeed);
                var (layer, mask) = _physics.GetHardCollision(fighter);
                for (var index = 0; index < 6; index++)
                for (var depth = 0; depth < 2; depth++)
                {
                    // At an intersection the outer arc can hit the door
                    // jamb while the next stride opens onto a side road.
                    var radians = index * 0.2f;
                    var offset = outward * MathF.Cos(radians) + side * (sign * MathF.Sin(radians));
                    var end = report.Offset(offset * (depth == 0 ? 3.75f : 3.05f));
                    var seconds = Vector2.Distance(start.Position, end.Position) / speed;
                    if (seconds > 1.3f || HasBallisticCover(_xform.ToMapCoordinates(end), _xform.ToMapCoordinates(report)) ||
                        !ClearReturnStep(fighter, start, end, layer, mask)) continue;
                    var exposure = 0f;
                    for (var i = 1; i <= 4; i++)
                    {
                        var sample = _xform.ToMapCoordinates(start.Offset((end.Position - start.Position) * (i / 4f)));
                        foreach (var rifle in rifles)
                            if (sample.InRange(rifle, 10) && !HasBallisticCover(sample, rifle))
                                exposure += seconds / 4;
                    }
                    // This leg ends at ability range. The entry evaluator
                    // separately budgets the hit and the route back to weeds.
                    var risk = 90 * exposure / hp.Value.Float();
                    if (wounds + risk < 0.45f)
                        result.Add((end, seconds, radians, risk + .35f * Crowding(posts, end.Position)));
                }
                return result;
            }
        }
    }

    // Pressure the rifle covering the approach while another shooter
    // handles the primary. A cast never changes a marine's aim or accuracy.
    private bool ScreenApproach(EntityUid uid, CMUCasteCoordinationComponent shooter, TimeSpan now)
    {
        var here = _xform.GetMapCoordinates(uid);
        var busy = new HashSet<EntityUid>();
        EntityUid? front = null;
        EntityUid? focus = null;
        var best = float.MaxValue;
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(here, 9))
        {
            var id = ally.Owner;
            var mate = ally.Comp;
            if (mate.Nest != shooter.Nest || !_coordinationHive.FromSameHive(uid, id) || !_mob.IsAlive(id)) continue;
            if (mate.VolleyUntil > now && mate.VolleyTarget is {} pressured) busy.Add(pressured);
            if (mate.Withdrawing || mate.Builder || mate.Guarding != null || mate.BreakApproach || !IsFrontliner(id) ||
                !TryComp<CMURunnerCombatComponent>(id, out var brain) || brain.Disengaging ||
                brain.EscapePoint != null || !AvailableFighter(id, mate, shooter.Nest) ||
                (mate.Pincer?.Target ?? mate.Strike?.Focus ?? brain.Target) is not {} enemy ||
                TerminatingOrDeleted(enemy) || !_mob.IsAlive(enemy) ||
                !_interaction.InRangeUnobstructed(id, enemy, 9) &&
                !_interaction.InRangeUnobstructed(uid, enemy, 10)) continue;
            var cost = Vector2.Distance(_xform.GetWorldPosition(id), _xform.GetWorldPosition(enemy))
                     - (mate.Pincer != null ? 4 : 0) - (mate.Strike?.Wing == uid ? 2 : 0);
            if (cost >= best) continue;
            best = cost;
            front = id;
            focus = enemy;
        }
        if (front is not {} lead || focus is not {} victim) return false;
        var attacker = Comp<CMUCasteCoordinationComponent>(lead);
        var position = _xform.GetMapCoordinates(lead);
        var lane = attacker.Pincer is {} split ? _xform.ToMapCoordinates(split.Lane(lead)) : _xform.GetMapCoordinates(victim);
        CasteOpening? choice = null;
        best = float.MaxValue;
        foreach (var gun in _lookup.GetEntitiesInRange<MarineComponent>(here, 10))
        {
            var id = gun.Owner;
            if (id == victim || busy.Contains(id) || !CanHunt(uid, id) || !_mob.IsAlive(id) ||
                HasComp<StunnedComponent>(id) || !_interaction.InRangeUnobstructed(uid, id, 10)) continue;
            var at = _xform.GetMapCoordinates(id);
            var range = Vector2.Distance(at.Position, here.Position);
            if (!at.InRange(lane, 10) || HasBallisticCover(at, lane) ||
                RangedResponse(uid, id, range) is not {} shot) continue;
            var firing = attacker.RecentRifles.Exists(r => r.Shooter == id && now - r.Seen < TimeSpan.FromSeconds(1.5));
            // Keep one opening shot for the main target. A recently
            // confirmed shooter or a developing pincer takes precedence.
            if (!firing && !busy.Contains(victim) && attacker.Pincer == null &&
                position.InRange(lane, 4) && CanFireFromHere(uid, victim)) continue;
            var score = range + Vector2.Distance(position.Position, at.Position) - (firing ? 6 : 0);
            if (score >= best) continue;
            best = score;
            choice = new CasteOpening(lead, uid, id, "ScreenApproach", shot, now);
        }
        // Maintain the primary lane between shots at the covering rifles.
        // Do not spend another projectile on a still-active volley.
        if (choice == null && attacker.Pincer != null && !busy.Contains(victim) &&
            _interaction.InRangeUnobstructed(uid, victim, 10) &&
            RangedResponse(uid, victim, Vector2.Distance(here.Position, _xform.GetWorldPosition(victim))) is {} opening)
            choice = new CasteOpening(lead, uid, victim, "CoverAdvance", opening, now);
        if (choice == null) return false;
        var fired = FireOpening(choice, attacker, now);
        return fired || shooter.ChargingBall != null;
    }
}
