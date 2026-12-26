using System.Numerics;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Lunge;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared._RMC14.Xenonids.ScissorCut;
using Content.Shared.DoAfter;
using Content.Shared.Movement.Components;
using Content.Shared.Stunnable;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed class CasteAssault(EntityUid shooter, EntityUid target, TimeSpan issued)
{
    public readonly EntityUid Shooter = shooter, Target = target;
    public readonly TimeSpan Issued = issued;
    public bool Hit;
}

public sealed partial class CMURunnerCombatSystem
{
    // Prefer the actual strike partner. A Ravager from another pair
    // counts only if it is already fighting our target.
    private bool HasEntryPartner(EntityUid uid, EntityUid target, CMUCasteCoordinationComponent a, TimeSpan now)
    {
        foreach (var friend in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(target), 5))
        {
            var id = friend.Owner;
            var mate = friend.Comp;
            if (id == uid || !IsFrontliner(id) || mate.Withdrawing || mate.BreakApproach || mate.Escort != null ||
                !AvailableFighter(id, mate, a.Nest) || !_coordinationHive.FromSameHive(uid, id) ||
                HasComp<XenoRestingComponent>(id) || _flames.IsOnFire(id) || WoundFraction(id) >= 0.4f ||
                !TryComp<CMURunnerCombatComponent>(id, out var plan) || plan.Disengaging || plan.EscapePoint != null ||
                plan.Target != target && !(mate.Strike is { Broken: false } pair && pair == a.Strike &&
                    pair.Focus == target) || !_interaction.InRangeUnobstructed(id, target, 5)) continue;
            // The Ravager can already be airborne, or still be due
            // to evaluate the same screened entry later in this tick.
            // Its active leap has already spent the cooldown.
            if (plan.LeapAction.Id == "ActionXenoAssault" && plan.Target == target)
            {
                if (HasComp<XenoLeapingComponent>(id) && HasPounceLane(id, target)) return true;
                var gap = Vector2.Distance(_xform.GetWorldPosition(id), _xform.GetWorldPosition(target));
                if (mate.Strike == a.Strike && mate.Opening == null && mate.Finish == null &&
                    CanPressScreen(id, plan, mate, _xform.GetMoverCoordinates(id), now) &&
                    ReadyAssault(id, target, gap)) return true;
            }
            if (_interaction.InRangeUnobstructed(id, target, 2.2f) ||
                TryComp<XenoScissorCutComponent>(id, out var cut) &&
                _interaction.InRangeUnobstructed(id, target, cut.Range) && HasPounceLane(id, target) &&
                (ReadyAction(id, "ActionXenoScissorCut") != null ||
                 mate.ContactTarget == target && now - mate.LastContact < TimeSpan.FromSeconds(0.65)))
                return true;
        }
        return false;
    }

    // Process the release on the following AI update. A cast can come from
    // another NPC's decision or a damage callback midway through a strike.
    private void OfferAssault(EntityUid shooter, CMUCasteCoordinationComponent gun, TimeSpan now)
    {
        gun.OfferVolley = false;
        if (gun.Nest == null || gun.VolleyTarget is not {} target || gun.VolleyUntil <= now ||
            HasComp<ActorComponent>(shooter) || !_mob.IsAlive(shooter) || TerminatingOrDeleted(target) ||
            !_mob.IsAlive(target) || !CanHunt(shooter, target) ||
            !_interaction.InRangeUnobstructed(shooter, target, 10)) return;

        bool Rotating(CMUCasteCoordinationComponent member) =>
            member.Sortie != null || member.Peek != null ||
            member.ReliefAt != default && now - member.ReliefAt < TimeSpan.FromSeconds(6) ||
            member.Departed != default && (member.Withdrawing ||
                member.Strike is {} rally && now - rally.Started < TimeSpan.FromSeconds(6));
        var returning = Rotating(gun);
        var report = _xform.GetMoverCoordinates(target);
        EntityUid? lead = null, wing = null;
        var best = float.MaxValue;
        var next = float.MaxValue;
        foreach (var candidate in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(shooter), 9))
        {
            var id = candidate.Owner;
            var a = candidate.Comp;
            if (!returning && !Rotating(a) || !IsFrontliner(id) ||
                a.Nest == null || a.Escort != null || a.StagingGas ||
                a.Strike?.Screen != null || a.Strike?.Assault != null || a.FrontGuard != null ||
                !AvailableFighter(id, a, gun.Nest) || !_coordinationHive.FromSameHive(shooter, id) ||
                !TryComp<CMURunnerCombatComponent>(id, out var brain) || !CanHunt(id, target)) continue;
            var hurt = WoundFraction(id);
            if (a.Withdrawing ? !ReadyReserve(id, a, hurt, now, pairedEntry: true) :
                hurt > 0.28f || !FrontReady(id, a, brain) ||
                a.Strike is {} active && active != gun.Strike && !IsFrontliner(active.Partner(id))) continue;
            var here = _xform.GetMoverCoordinates(id);
            var gap = Vector2.Distance(here.Position, report.Position);
            if (here.EntityId != report.EntityId || gap > 10 || gap < 1.5f) continue;
            var score = gap + hurt * 8 - (a.Strike != null ? 2 : 0);
            if (score >= best)
            {
                if (score < next)
                {
                    next = score;
                    wing = id;
                }
                continue;
            }
            next = best;
            wing = lead;
            lead = id;
            best = score;
        }

        if (lead is not {} first) return;
        var one = Comp<CMUCasteCoordinationComponent>(first);
        // Keep an existing melee pair intact. A lone melee can act with
        // its current shooter, never with an already retreating gun.
        if (wing == null && one.Strike != null && one.Strike == gun.Strike &&
            !gun.Withdrawing && !gun.BreakApproach && AvailableFighter(shooter, gun, gun.Nest) &&
            (gun.ReliefAt != default && now - gun.ReliefAt < TimeSpan.FromSeconds(6) ||
             gun.VolleyHit || _interaction.InRangeUnobstructed(first, target, 5)))
            wing = shooter;
        if (wing is not {} second || Vector2.DistanceSquared(_xform.GetWorldPosition(first),
                _xform.GetWorldPosition(second)) > 81) return;
        var two = Comp<CMUCasteCoordinationComponent>(second);
        if (one.Strike != null && one.Strike != gun.Strike && one.Strike != two.Strike ||
            two.Strike != null && two.Strike != gun.Strike && two.Strike != one.Strike) return;

        if (one.Strike == null || one.Strike != two.Strike)
        {
            // Do not send a distant reserve into the street to join a
            // fighter already in contact or to meet another injured wing.
            var leadDistance = Vector2.Distance(_xform.GetMoverCoordinates(first).Position, report.Position);
            var wingDistance = Vector2.Distance(_xform.GetMoverCoordinates(second).Position, report.Position);
            if (Math.Abs(leadDistance - wingDistance) > 3.5f ||
                WoundFraction(first) + WoundFraction(second) > 0.5f) return;
            foreach (var id in new[] { first, second })
            {
                var plan = Comp<CMURunnerCombatComponent>(id);
                LeaveRest(id, plan);
                if (plan.RestingInCover) return;
            }
            // Release the shooter only when its former partner has
            // actually found a second melee fighter to enter with.
            if (one.Strike != null || two.Strike != null) EndStrike(gun);
            Prepare(one);
            Prepare(two);
            StartStrike(first, second, report, now);
        }
        var strike = one.Strike!;
        strike.Assault = new CasteAssault(shooter, target, now) { Hit = gun.VolleyHit };
        strike.Report = report;
        strike.Focus = target;
        strike.Seen = now;
        strike.Detour = strike.FlankTarget = null;
        strike.Approach.Clear();
        CancelPincer(one);
        CancelPincer(two);
        one.NextAssault = two.NextAssault = now;

        void Prepare(CMUCasteCoordinationComponent member)
        {
            if (!member.Withdrawing) return;
            member.LastReserveLaunch = now;
            member.Relieving = gun.Relieving is {} patient && patient != first && patient != second
                ? patient : shooter;
            member.ReliefAt = now;
        }
    }

    // Use the native reach attack before spending Assault. A partner
    // declining its own landing must not erase a cut already in reach.
    private bool CutFromHere(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent member, EntityUid target, TimeSpan now)
    {
        if (!TryComp<XenoScissorCutComponent>(uid, out var cut) || TerminatingOrDeleted(target) ||
            !_mob.IsAlive(target) || !CanHunt(uid, target) ||
            !_interaction.InRangeUnobstructed(uid, target, cut.Range) ||
            !HasPounceLane(uid, target)) return false;
        if (!TryCasteAction(uid, brain, target, "ActionXenoScissorCut")) return false;
        member.NextSupport = now;
        brain.Decision = RunnerDecision.UsingCasteAbility;
        brain.PlanReason = "Cut the acid target and keep Assault for the exit";
        return true;
    }

    private void CoverBrokenAssault(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent member, TimeSpan now)
    {
        if (member.Strike is not { Broken: true, Assault: {} push } ||
            now - push.Issued > TimeSpan.FromSeconds(2.3) || member.Withdrawing || member.BreakApproach ||
            member.PassContacts > 0 || member.Opening != null || member.Finish != null ||
            brain.EscapePoint != null || brain.Disengaging || brain.TackleTarget != null ||
            !HasComp<XenoScissorCutComponent>(uid) || HasComp<XenoLeapingComponent>(uid) ||
            _flames.IsOnFire(uid) || WoundFraction(uid) >= 0.40f) return;
        // A guard may already have been assigned. Fire without changing
        // its destination or interrupting a leap, cover order or withdrawal.
        if (HasComp<StunnedComponent>(uid) || HasComp<ActiveDoAfterComponent>(uid) ||
            HasComp<XenoRestingComponent>(uid)) return;
        if (CutFromHere(uid, brain, member, push.Target, now))
            brain.PlanReason = "Cut from reach to cover the aborted entry";
    }

    // Stage on the report. Cross the last exposed tiles only with a hit,
    // a partner entering range, or a real opportunity to finish the target.
    private bool ExploitVolley(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent a, CasteStrike strike, CasteAssault push, TimeSpan now)
    {
        var target = push.Target;
        var buddy = strike.Partner(uid);
        if (now - push.Issued > TimeSpan.FromSeconds(2.3) || !HasBackup(uid, strike) ||
            HasComp<StunnedComponent>(buddy) ||
            TerminatingOrDeleted(target) || !_mob.IsAlive(target) || !CanHunt(uid, target) ||
            a.BreakApproach || brain.Disengaging || brain.EscapePoint != null)
        {
            strike.Assault = null;
            return false;
        }
        if (!IsFrontliner(uid) || a.PassContacts > 0 || a.Opening != null || a.Finish != null ||
            a.Guarding != null || brain.TackleTarget != null || HasComp<XenoLeapingComponent>(uid) ||
            HasComp<XenoActiveLungeComponent>(uid) || !AvailableFighter(uid, a, a.Nest)) return false;
        if (now < a.NextAssault) return true;
        a.NextAssault = now + TimeSpan.FromSeconds(0.1);
        if (TryComp<CMUCasteCoordinationComponent>(push.Shooter, out var gun) &&
            gun.VolleyTarget == target && gun.VolleyHit && gun.VolleyUntil >= push.Issued)
            push.Hit = true;
        var here = _xform.GetMoverCoordinates(uid);
        var ally = _xform.GetMoverCoordinates(buddy);
        var visible = _interaction.InRangeUnobstructed(uid, target, 10);
        if (visible || _interaction.InRangeUnobstructed(buddy, target, 10))
        {
            strike.Report = _xform.GetMoverCoordinates(target);
            strike.Seen = now;
        }
        if (here.EntityId != strike.Report.EntityId || now - strike.Seen > TimeSpan.FromSeconds(0.85))
        {
            strike.Assault = null;
            return false;
        }
        var offset = strike.Report.Position - here.Position;
        var gap = offset.Length();
        var otherGap = Vector2.Distance(ally.Position, strike.Report.Position);
        var front = IsFrontliner(buddy);
        var together = front ? _interaction.InRangeUnobstructed(buddy, target, 4.5f) || LungingAt(buddy, target) :
            _interaction.InRangeUnobstructed(buddy, target, 7) && push.Hit;
        if (visible)
        {
            brain.Target = target;
            brain.LastSeen = strike.Report;
            a.FocusUntil = now + TimeSpan.FromSeconds(0.35);
            if (gap <= 1.55f)
            {
                brain.NextThink = now;
                return false;
            }
            var commit = together || push.Hit && front && otherGap <= 6 && gap >= otherGap - 2 ||
                CanPickOff(uid, target, now);
            var rv = brain.LeapAction.Id == "ActionXenoAssault";
            if (rv && CutFromHere(uid, brain, a, target, now)) return true;
            if (commit && CanStrikeNow(uid, target, now))
            {
                if (!rv && TryCasteAction(uid, brain, target, "ActionXenoLunge"))
                {
                    StartAttackManeuver(uid, brain, RunnerDecision.UsingCasteAbility);
                    brain.PlanReason = "Lunge into the shared acid target";
                    return true;
                }
                if (rv && gap > 2.5f && ReadyAssault(uid, target, gap) && Launch(uid, brain, target, offset, false))
                {
                    brain.PlanReason = "Assault alongside the Warrior under acid fire";
                    return true;
                }
                if (a.BreakApproach) return true;
            }
            if ((!commit && gap < 3.5f) || !_thresholds.TryGetIncapThreshold(uid, out var limit))
                return false;
            // Exposure lasts until the next useful action, not until
            // walking all the way onto the marine's tile. Lunge itself
            // must still pass the full landing and withdrawal forecast.
            var reach = rv && TryComp<XenoScissorCutComponent>(uid, out var blade) &&
                ReadyAction(uid, "ActionXenoScissorCut") != null ? blade.Range :
                !rv && together && ReadyAction(uid, "ActionXenoLunge") != null ? 4f : 1.1f;
            var travel = 0.2f + Math.Max(0, gap - reach) /
                Math.Max(1, Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed);
            if (a.BreachTarget != target &&
                WoundFraction(uid) + IncomingRate(brain.IncomingHits, now) * travel / limit.Value.Float() > 0.44f)
            {
                a.BreakApproach = true;
                a.NextSupport = now;
                brain.PlanReason = "Break off before the exposed crossing";
                return true;
            }
        }
        else if (StageSeparateLanes(uid, brain, strike, here, ally, now)) return true;
        if (front && gap > 4 && otherGap > gap + 1.5f && !brain.TookHit &&
            !visible && HasBallisticCover(_xform.ToMapCoordinates(strike.Report), _xform.ToMapCoordinates(here)))
        {
            // Wait in cover, never in the rifle lane. The sighting expires
            // if neither partner can refresh it from here.
            _steering.Unregister(uid);
            brain.Decision = RunnerDecision.AdvancingTogether;
            brain.PlanReason = "Let the second attacker catch up behind cover";
            return true;
        }
        Move(uid, strike.Report, visible ? 1.1f : 0.8f, immediate: true);
        brain.Decision = RunnerDecision.AdvancingTogether;
        brain.PlanReason = push.Hit ? "Close together on the acid hit" : "Move up with the incoming volley";
        return true;
    }
}
