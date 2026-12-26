using System.Numerics;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Pheromones;
using Content.Shared._RMC14.Xenonids.Plasma;
using Content.Shared.DoAfter;
using Content.Shared.Mobs;
using Content.Shared.Movement.Components;
using Content.Shared.Stunnable;
using Robust.Shared.Map;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private XenoPlasmaSystem _supportPlasma = default!;

    // A short, shared commitment is revalidated on both partners' updates.
    // Estimate one reachable swing per attacker. Neither knockback damage
    // nor a second hit from an ability is guaranteed.
    private bool ForecastSwing(EntityUid uid, CMURunnerCombatComponent brain, EntityUid victim,
        TimeSpan now, out float seconds, out float damage, out float safeFor)
    {
        seconds = damage = safeFor = 0;
        if (!_mob.IsAlive(uid) || HasComp<ActorComponent>(uid) || HasComp<StunnedComponent>(uid) ||
            HasComp<ActiveDoAfterComponent>(uid) || HasComp<XenoLeapingComponent>(uid) ||
            !_interaction.InRangeUnobstructed(uid, victim, 4.5f) || !CanHunt(uid, victim) ||
            !_melee.TryGetWeapon(uid, out _, out var weapon) ||
            !_thresholds.TryGetIncapThreshold(uid, out var limit))
            return false;

        var remaining = limit.Value.Float() - _damage.GetTotalDamage(uid).Float();
        var rate = IncomingRate(brain.IncomingHits, now);
        var reserve = limit.Value.Float() * 0.16f;
        safeFor = (remaining - reserve) / MathF.Max(1, rate);
        var reach = _range.GetUserLightAttackRange(uid, victim, weapon);
        var gap = Vector2.Distance(_xform.GetWorldPosition(uid), _xform.GetWorldPosition(victim));
        if (gap > reach && !_steering.CanMoveStraightTo(uid, _xform.GetMapCoordinates(victim))) return false;
        var speed = MathF.Max(0.5f, Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed);
        seconds = MathF.Max(Math.Max(0, (float)(weapon.NextAttack - now).TotalSeconds),
            MathF.Max(0, gap - reach) / speed);
        damage = weapon.Damage.GetTotal().Float() * 0.8f;
        if (brain.LastClaw is {} hit && hit.Target == victim && now - hit.Time < DamageWindow)
            damage = Math.Min(hit.Damage, weapon.Damage.GetTotal().Float() * 1.2f);
        return seconds <= 0.78f && safeFor > seconds + 0.35f && damage > 0;
    }

    private bool TryFinishTogether(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent a, TimeSpan now)
    {
        if (a.Finish is not {} plan)
        {
            if (now < a.NextFinish) return false;
            a.NextFinish = now + TimeSpan.FromSeconds(0.15);
            var location = _xform.GetMapCoordinates(uid);
            var best = float.PositiveInfinity;
            foreach (var contact in _lookup.GetEntitiesInRange<MarineComponent>(location, 4.5f))
            {
                var target = contact.Owner;
                if (!_mob.IsAlive(target) || !_interaction.InRangeUnobstructed(uid, target, 4.5f) ||
                    !_thresholds.TryGetThresholdForState(target, MobState.Critical, out var limit)) continue;
                var left = limit.Value.Float() - _damage.GetTotalDamage(target).Float();
                if (left <= 0 || left > limit.Value.Float() * 0.5f ||
                    !ForecastSwing(uid, brain, target, now, out var first, out var hit, out var safe)) continue;
                foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(location, 6))
                {
                    var id = ally.Owner;
                    var mate = ally.Comp;
                    if (id == uid || mate.Nest != a.Nest || mate.Builder || mate.Withdrawing ||
                        mate.Finish != null || mate.Guarding != null || mate.Strike != a.Strike || !_coordinationHive.FromSameHive(uid, id) ||
                        !TryComp<CMURunnerCombatComponent>(id, out var other) ||
                        !ForecastSwing(id, other, target, now, out var second, out var assist, out var safePartner))
                        continue;
                    var eta = MathF.Max(first, second);
                    if (left > hit + assist || Math.Min(safe, safePartner) < eta + 0.35f) continue;
                    var cost = eta + left / (hit + assist);
                    if (cost >= best) continue;
                    best = cost;
                    a.Finish = new CasteFinish(uid, id, target, now + TimeSpan.FromSeconds(0.95));
                }
            }
            if (a.Finish is not {} offer) return false;
            plan = offer;
            var partner = Comp<CMUCasteCoordinationComponent>(plan.Second);
            partner.Finish = plan;
            partner.NextSupport = now;
        }
        var victim = plan.Target;
        var buddy = plan.First == uid ? plan.Second : plan.First;
        if (now >= plan.Deadline || TerminatingOrDeleted(victim) || !_mob.IsAlive(victim) ||
            TerminatingOrDeleted(buddy) || !TryComp<CMUCasteCoordinationComponent>(buddy, out var friend) ||
            friend.Finish != plan || friend.Withdrawing || !_coordinationHive.FromSameHive(uid, buddy) ||
            !TryComp<CMURunnerCombatComponent>(buddy, out var companion) ||
            !_thresholds.TryGetThresholdForState(victim, MobState.Critical, out var threshold) ||
            !ForecastSwing(uid, brain, victim, now, out var etaSelf, out var selfHit, out var budget) ||
            !_melee.TryGetWeapon(uid, out var weaponId, out var weapon))
            return Release();

        var remaining = threshold.Value.Float() - _damage.GetTotalDamage(victim).Float();
        if (remaining <= 0) return Release();
        // Once one hit has landed, the other attacker can finish even
        // while the first claw is cooling down.
        if (remaining > selfHit &&
            (!ForecastSwing(buddy, companion, victim, now, out var etaMate, out var nextHit, out var mateBudget) ||
             remaining > selfHit + nextHit || Math.Min(budget, mateBudget) < Math.Max(etaSelf, etaMate) + 0.35f))
            return Release();

        if (a.Opening is {} opening)
        {
            a.Opening = null;
            Coordination?.Invoke(opening, "Lost");
        }
        StopAmbush(uid, brain);
        ClearManeuver(brain);
        brain.Target = victim;
        brain.Decision = RunnerDecision.FinishingTogether;
        brain.Exchange = ExchangeDecision.Finish;
        brain.PlanReason = $"Combined claws can cover {MathF.Ceiling(remaining)} remaining damage before withdrawal";
        brain.NextThink = now;
        var reach = _range.GetUserLightAttackRange(uid, victim, weapon);
        if (_interaction.InRangeUnobstructed(uid, victim, reach))
        {
            _steering.Unregister(uid);
            if (weapon.NextAttack <= now) Slash(uid, brain, victim, weaponId, weapon);
        }
        else
            Move(uid, _xform.GetMoverCoordinates(victim), reach * 0.75f, immediate: true);
        return true;

        bool Release()
        {
            a.Finish = null;
            a.NextFinish = now + TimeSpan.FromSeconds(0.6);
            return false;
        }
    }

    private void ChooseSupportAura(EntityUid uid, CMUCasteCoordinationComponent a, TimeSpan now)
    {
        if (now < a.NextAura || !HasComp<XenoPheromonesComponent>(uid)) return;
        a.NextAura = now + TimeSpan.FromSeconds(0.4);
        var resting = false;
        var exposed = false;
        var attacking = false;
        var recovery = false;
        var frenzy = false;
        var warding = false;
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(uid), 8))
        {
            var id = ally.Owner;
            if (!_coordinationHive.FromSameHive(uid, id) || _mob.IsDead(id)) continue;
            if (id != uid)
            {
                var aura = _pheromones.ActiveMode(id);
                frenzy |= aura == XenoPheromones.Frenzy;
                recovery |= aura == XenoPheromones.Recovery;
                warding |= aura == XenoPheromones.Warding;
            }
            if (!TryComp<CMURunnerCombatComponent>(id, out var plan)) continue;
            var hurt = _damage.GetTotalDamage(id).Float() > 0;
            var healing = hurt && _weeds.IsOnFriendlyWeeds(id) && !_flames.IsOnFire(id) &&
                          (_mob.IsCritical(id) || plan.RestingInCover || ally.Comp.Withdrawing);
            resting |= healing;
            var underFire = ally.Comp.LastRifleHit != default &&
                            now - ally.Comp.LastRifleHit < TimeSpan.FromSeconds(0.9);
            exposed |= underFire && (ally.Comp.Withdrawing || _mob.IsCritical(id) || ally.Comp.Builder);
            if (ally.Comp.Builder || ally.Comp.Withdrawing || !_mob.IsAlive(id)) continue;
            attacking |= ally.Comp.PassContacts > 0 && now - ally.Comp.LastContact < TimeSpan.FromSeconds(0.8) ||
                plan.Target is {} enemy && !TerminatingOrDeleted(enemy) && _mob.IsAlive(enemy) &&
                _interaction.InRangeUnobstructed(id, enemy, 5) &&
                (underFire || plan.Decision is RunnerDecision.ClosingToStrike or RunnerDecision.Pressing or
                    RunnerDecision.Leaping or RunnerDecision.FinishingTogether or RunnerDecision.FollowingUp);
        }
        var active = _pheromones.ActiveMode(uid);
        XenoPheromones? next =
            exposed && !warding ? XenoPheromones.Warding :
            resting && !recovery ? XenoPheromones.Recovery :
            attacking && !frenzy ? XenoPheromones.Frenzy : null;
        if (active == next || active != null && now < a.HoldAuraUntil &&
            next is not (XenoPheromones.Recovery or XenoPheromones.Warding)) return;
        if (active != null) _pheromones.DeactivatePheromones(uid);
        // Keep plasma for a weed node and a screen. The native choice
        // handler charges the activation and its normal ongoing upkeep.
        if (next is not {} mode || !TryComp<XenoPlasmaComponent>(uid, out var plasma) ||
            !_supportPlasma.HasPlasma((uid, plasma), 230) ||
            !_pheromones.TryStartPheromones(uid, mode)) return;
        a.HoldAuraUntil = now + TimeSpan.FromSeconds(2.5);
    }

    private bool IsLastAttacker(EntityUid uid, CMUCasteCoordinationComponent a, CMURunnerCombatComponent brain, TimeSpan now)
    {
        if (a.Strike != null || brain.Target is not {} target || TerminatingOrDeleted(target) ||
            now < a.NextIsolationCheck) return false;
        a.NextIsolationCheck = now + TimeSpan.FromSeconds(0.25);
        var pulledBack = false;
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(uid), 14))
        {
            if (ally.Owner == uid || ally.Comp.Nest != a.Nest || ally.Comp.Builder ||
                !_coordinationHive.FromSameHive(uid, ally.Owner)) continue;
            if (_mob.IsAlive(ally.Owner) && !ally.Comp.Withdrawing && !HasComp<ActorComponent>(ally.Owner))
                return false;
            pulledBack = true;
        }
        return pulledBack && !CanPickOff(uid, target, now) &&
            (brain.SupportingMarine != null || EstimateOpposition(uid, brain, now) >= 2);
    }

}
