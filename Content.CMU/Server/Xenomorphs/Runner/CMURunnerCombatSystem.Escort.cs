using System.Numerics;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared._RMC14.Xenonids.ScissorCut;
using Content.Shared.DoAfter;
using Content.Shared.Stunnable;
using Robust.Shared.Map;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed record CasteEscort(EntityUid Wounded, EntityUid Guard, EntityUid Pursuer,
    TimeSpan Until, float InitialWounds);

public sealed partial class CMURunnerCombatSystem
{
    private void ReleaseEscort(CasteEscort duty)
    {
        if (TryComp<CMUCasteCoordinationComponent>(duty.Guard, out var guard) && guard.Guarding == duty)
            guard.Guarding = null;
        if (TryComp<CMUCasteCoordinationComponent>(duty.Wounded, out var wounded) && wounded.Escort == duty)
        {
            wounded.Escort = null;
            wounded.NextCover = _time.CurTime;
        }
    }

    private float WoundFraction(EntityUid uid) =>
        _thresholds.TryGetIncapThreshold(uid, out var threshold)
            ? _damage.GetTotalDamage(uid).Float() / MathF.Max(1, threshold.Value.Float()) : 1;

    // A shot can be reported around a corner but the guard must have its
    // own sighting. A nearby marine running down the escape lane also counts.
    private bool ThreatensRetreat(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityUid marine, TimeSpan now, out float urgency)
    {
        urgency = 0;
        if (TerminatingOrDeleted(marine) || !_mob.IsAlive(marine) || HasComp<StunnedComponent>(marine) ||
            !_interaction.InRangeUnobstructed(uid, marine, 10)) return false;
        var at = _xform.GetMapCoordinates(marine);
        var here = _xform.GetMapCoordinates(uid);
        if (HasBallisticCover(at, here)) return false;
        var delta = here.Position - at.Position;
        var gap = delta.Length();
        var recent = brain.IncomingByMarine.TryGetValue(marine, out var hits) && hits.Count > 0 &&
                     now - hits[^1].Time < TimeSpan.FromSeconds(0.8);
        var firing = recent || a.RecentRifles.Exists(s => s.Shooter == marine &&
            now - s.Seen < TimeSpan.FromSeconds(0.8));
        var closing = Vector2.Dot(_physics.GetMapLinearVelocity(marine), Bearing(delta));
        if (!firing && (gap > 4.5f || closing < 0.8f)) return false;
        urgency = (firing ? 4 : 0) + (recent ? Math.Min(4, IncomingRate(hits!, now) / 60) : 0) +
                  Math.Clamp(closing, 0, 3) + Math.Max(0, 5 - gap);
        return true;
    }

    private string? CoverAction(EntityUid id, EntityUid marine, float gap, bool canChannel)
    {
        if (IsRunner(id)) return RangedResponse(id, marine, gap);
        if (!TryComp<CMUCasteCombatComponent>(id, out var kit)) return null;

        // Stop the pursuit without launching the helper past the fighter
        // it is screening. Prefer quick shots over stationary channels.
        string? best = null;
        var priority = 0;
        foreach (var (action, range) in kit.Attacks)
        {
            // The usual opener prefers a short cut, but an escort can
            // reach across the full arc without stepping into the lane.
            if (action.Id == "ActionXenoScissorCut" && TryComp<XenoScissorCutComponent>(id, out var cut))
            {
                if (gap > cut.Range || !HasPounceLane(id, marine)) continue;
            }
            else if (gap > range) continue;
            var score = action.Id switch
            {
                "ActionXenoTailSweep" or "ActionXenoPunch" => 6,
                "ActionXenoScissorCut" or "ActionXenoTailSlam" => 5,
                "ActionXenoFling" => 4,
                "ActionXenoSpitPraetorian" or "ActionXenoSpit" => 4,
                "ActionXenoTailStab" or "ActionXenoTailStabCorrosive" => 3,
                "ActionXenoSprayAcid" or "ActionXenoSprayAcidPraetorian" when canChannel => 2,
                "ActionXenoAcidBall" when canChannel && gap > 3 && _weeds.IsOnFriendlyWeeds(id) => 1,
                _ => 0,
            };
            if (score <= priority || ReadyAction(id, action.Id) == null) continue;
            priority = score;
            best = action.Id;
        }
        return best;
    }

    private void RequestCover(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a, TimeSpan now)
    {
        if (a.Escort != null || a.Guarding != null || now < a.NextCover || a.Nest == null) return;
        a.NextCover = now + TimeSpan.FromSeconds(0.24);
        var here = _xform.GetMapCoordinates(uid);
        var threats = new List<(EntityUid Id, float Urgency)>();
        foreach (var marine in _lookup.GetEntitiesInRange<MarineComponent>(here, 10))
            if (ThreatensRetreat(uid, brain, a, marine.Owner, now, out var urgency))
                threats.Add((marine.Owner, urgency));
        if (threats.Count == 0) return;
        var wounds = WoundFraction(uid);
        var best = float.NegativeInfinity;
        CasteEscort? choice = null;
        string? response = null;
        var intercept = false;
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(here, 8))
        {
            var id = ally.Owner;
            var mate = ally.Comp;
            if (id == uid || !SharedRally(mate.Nest, a.Nest) || mate.Guarding != null || mate.Escort != null ||
                mate.BatteryDuty || mate.StagingGas || mate.PressingContact ||
                mate.PassContacts > 0 && now - mate.LastContact < TimeSpan.FromSeconds(0.9) ||
                mate.Strike is { Screen: not null, Broken: false } ||
                mate.NextPeel > now || mate.BreakApproach || mate.Finish != null || mate.Opening != null ||
                !_mob.IsAlive(id) || !_coordinationHive.FromSameHive(uid, id) ||
                HasComp<ActorComponent>(id) || _flames.IsOnFire(id) ||
                HasComp<StunnedComponent>(id) || HasComp<XenoLeapingComponent>(id) ||
                HasComp<ActiveDoAfterComponent>(id) || !TryComp<CMURunnerCombatComponent>(id, out var other))
                continue;
            var hurt = WoundFraction(id);
            if (hurt > 0.30f || hurt > wounds || wounds > 0 && hurt >= wounds ||
                hurt - mate.LaunchWounds >= 0.21f) continue;
            var resting = HasComp<XenoRestingComponent>(id);
            if (resting && (!mate.Withdrawing || hurt >= 0.20f || !IsFrontliner(id) ||
                !_weeds.IsOnFriendlyWeeds(id) || other.TookHit)) continue;
            var position = _xform.GetMapCoordinates(id);
            var distance = Vector2.Distance(position.Position, here.Position);
            foreach (var (enemy, urgency) in threats)
            {
                var at = _xform.GetMapCoordinates(enemy);
                if (!CanHunt(id, enemy) || !_interaction.InRangeUnobstructed(id, enemy, 10) ||
                    HasBallisticCover(position, at)) continue;
                var gap = Vector2.Distance(position.Position, at.Position);
                // An ability can disrupt a shooter from the side. Prefer a
                // body that can physically get between this rifle and the casualty.
                var screen = wounds > hurt && CanScreen(mate, other, hurt, resting) && distance <= 3 &&
                             TryScreenPoint(id, uid, enemy, out _);
                var action = CoverAction(id, enemy, gap, !screen && !mate.Withdrawing && !other.TookHit);
                if (!screen && action == null) continue;
                var partner = mate.Strike is { Broken: true } pair && pair.Partner(id) == uid;
                var score = urgency + (screen ? 12 : 0) + (action != null ? 4 : 0) + (partner ? 2 : 0)
                    - hurt * 16 - distance * 0.45f - gap * 0.15f - (other.TookHit ? 2 : 0);
                if (score <= best) continue;
                best = score;
                intercept = screen;
                response = action;
                choice = new CasteEscort(uid, id, enemy, now + TimeSpan.FromSeconds(1.25), hurt);
            }
        }
        if (choice is not {} duty) return;
        var guard = Comp<CMUCasteCoordinationComponent>(duty.Guard);
        var plan = Comp<CMURunnerCombatComponent>(duty.Guard);
        if (HasComp<XenoRestingComponent>(duty.Guard))
        {
            LeaveRest(duty.Guard, plan);
            if (plan.RestingInCover) return;
        }
        guard.Guarding = a.Escort = duty;
        if (response != null) FireCover(duty, guard, plan, response, now);
        // Do not break another strike, a builder's job or a recovery cycle
        // just because a quick interrupt was possible from that position.
        if (!intercept)
        {
            ReleaseEscort(duty);
            a.NextCover = now + TimeSpan.FromSeconds(0.3);
            return;
        }
        guard.NextSupport = now;
    }

    private static bool CanScreen(CMUCasteCoordinationComponent mate, CMURunnerCombatComponent other, float hurt, bool resting) =>
        hurt < 0.2f && !mate.Builder && !other.Disengaging && other.EscapePoint == null && mate.Strike is not { Broken: false } &&
        (!mate.Withdrawing || resting || other.Decision == RunnerDecision.ReturningToWeeds);

    private void FireCover(CasteEscort duty, CMUCasteCoordinationComponent guard,
        CMURunnerCombatComponent brain, string action, TimeSpan now)
    {
        var call = new CasteOpening(duty.Wounded, duty.Guard, duty.Pursuer, "CoverRetreat", action, now);
        Coordination?.Invoke(call, "Call");
        guard.NextPeel = now + TimeSpan.FromSeconds(0.3);
        if (!TryCasteAction(duty.Guard, brain, duty.Pursuer, action))
        {
            Coordination?.Invoke(call, "Lost");
            return;
        }
        if (action == "ActionXenoAcidBall" && guard.ChargingBall != null)
        {
            guard.BallCall = call;
            return;
        }
        guard.Covering = duty.Wounded;
        guard.CoveredAt = now;
        guard.NextPeel = now + TimeSpan.FromSeconds(0.6);
        Coordination?.Invoke(call, HasComp<ActiveDoAfterComponent>(duty.Guard) ? "Started" : "Cast");
    }

    private bool TryScreenPoint(EntityUid uid, EntityUid wounded, EntityUid enemy, out EntityCoordinates screen)
    {
        var here = _xform.GetMoverCoordinates(uid);
        var ally = _xform.GetMoverCoordinates(wounded);
        var source = _xform.GetMoverCoordinates(enemy);
        screen = default;
        if (ally.EntityId != here.EntityId || source.EntityId != here.EntityId) return false;
        // Lead a moving ally by one short stride. Project onto the finite
        // rifle lane *after* leading, so a turn cannot offset the guard sideways.
        var velocity = _physics.GetMapLinearVelocity(wounded);
        var lead = Bearing(velocity) * Math.Min(0.55f, velocity.Length() * 0.12f);
        var (layer, mask) = _physics.GetHardCollision(uid);
        for (var pass = 0; pass < 2; pass++)
        {
            var end = ally.Position + (pass == 0 ? lead : Vector2.Zero);
            var lane = source.Position - end;
            var length = lane.Length();
            if (length < 0.8f) continue;
            var toward = lane / length;
            // Meet the retreating ally as it passes. Never run past a
            // nearby marine or dive deep into the firing line.
            var depth = Math.Clamp(Vector2.Dot(here.Position - end, toward), 0.68f, 1.35f);
            var point = ally.Offset(end - ally.Position + toward * Math.Min(depth, length - 0.55f));
            var stride = point.Position - here.Position;
            if (stride.LengthSquared() > 4.8f || Vector2.Dot(stride, toward) > 1.35f ||
                !ClearReturnStep(uid, here, point, layer, mask)) continue;
            screen = point;
            return true;
        }
        return false;
    }

    private bool CoverWithdrawal(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        CasteEscort duty, float wounds, bool withdraw, TimeSpan now)
    {
        var ally = duty.Wounded;
        var enemy = duty.Pursuer;
        if (withdraw || now >= duty.Until || wounds >= 0.2f ||
            wounds - duty.InitialWounds >= 0.08f || _flames.IsOnFire(uid) || HasComp<StunnedComponent>(uid) ||
            TerminatingOrDeleted(ally) || !_mob.IsAlive(ally) || HasComp<ActorComponent>(ally) ||
            !TryComp<CMUCasteCoordinationComponent>(ally, out var wounded) || wounded.Escort != duty ||
            !wounded.Withdrawing || wounded.ReadyAtNest || !SharedRally(wounded.Nest, a.Nest) ||
            !_coordinationHive.FromSameHive(uid, ally) || wounds > WoundFraction(ally) ||
            !TryComp<CMURunnerCombatComponent>(ally, out var other) ||
            other.Decision == RunnerDecision.HealingOnWeeds ||
            !ThreatensRetreat(ally, other, wounded, enemy, now, out _) ||
            !_interaction.InRangeUnobstructed(uid, enemy, 10) ||
            HasBallisticCover(_xform.GetMapCoordinates(uid), _xform.GetMapCoordinates(enemy)))
        {
            ReleaseEscort(duty);
            _steering.Unregister(uid);
            brain.NextThink = now;
            return false;
        }

        brain.Decision = RunnerDecision.CoveringWithdrawal;
        brain.PlanReason = "Keep the pursuer off the retreating fighter";
        if (HasComp<ActiveDoAfterComponent>(uid)) return true;
        var distance = Vector2.Distance(_xform.GetWorldPosition(uid), _xform.GetWorldPosition(enemy));
        if (now >= a.NextPeel && CoverAction(uid, enemy, distance, false) is {} action)
        {
            FireCover(duty, a, brain, action, now);
            if (HasComp<ActiveDoAfterComponent>(uid)) return true;
        }
        // A short-range pursuer is precisely when the ally needs to pass us.
        // A single glancing hit should not send the guard racing ahead again.
        if (TryScreenPoint(uid, ally, enemy, out var screen))
        {
            brain.PlanReason = "Move between the rifle and the retreating fighter";
            a.NextSupport = now + _time.TickPeriod;
            Move(uid, screen, 0.08f, immediate: true);
            return true;
        }

        ReleaseEscort(duty);
        _steering.Unregister(uid);
        brain.NextThink = now;
        return false;
    }
}
