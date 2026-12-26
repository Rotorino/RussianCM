using System.Numerics;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared.DoAfter;
using Content.Shared.Mobs;
using Robust.Shared.Map;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    // Use the original contact handoff below ObserveSupport. Count only
    // nearby hive mates, including any that switched earlier this tick.
    private bool ShareContact(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        MapCoordinates here, TimeSpan now, out bool keep)
    {
        keep = false;
        if (!TryComp<CMUCasteCoordinationComponent>(uid, out var group) ||
            brain.TackleTarget != null || brain.EscapePoint != null || brain.Disengaging ||
            brain.Ambush != null || HasComp<XenoLeapingComponent>(uid) || HasComp<ActiveDoAfterComponent>(uid))
            return false;

        keep = (group.Strike?.Focus == target || now < group.FocusUntil) && _interaction.InRangeUnobstructed(uid, target, 10);
        if (!keep && group.Nest != null && CanStrikeNow(uid, target, now))
            keep = true;
        if (keep || now < group.NextReview || !_interaction.InRangeUnobstructed(uid, target, 10))
            return false;

        group.NextReview = now + TimeSpan.FromSeconds(0.25);
        // A ready pair should not count an attacker on the far side
        // of a completed resin wall against its focus limit.
        var pressure = group.Pressure;
        pressure.Clear();
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(here, 9f))
        {
            if (uid == ally.Owner || ally.Comp.Builder || ally.Comp.Withdrawing || !_mob.IsAlive(ally.Owner) || HasComp<ActorComponent>(ally.Owner) ||
                !_coordinationHive.FromSameHive(uid, ally.Owner) ||
                !TryComp<CMURunnerCombatComponent>(ally.Owner, out var other) ||
                other.Target is not {} engaged || other.EscapePoint != null || TerminatingOrDeleted(engaged) ||
                !_interaction.InRangeUnobstructed(ally.Owner, engaged, 10) ||
                other.Decision is RunnerDecision.HoldingCover or RunnerDecision.AmbushingCorner)
                continue;
            pressure[engaged] = pressure.GetValueOrDefault(engaged) + 1;
            if (engaged == target && ally.Comp.VolleyTarget == target && ally.Comp.VolleyUntil > now &&
                TryComp<CMUCasteCombatComponent>(uid, out var kit) && kit.Opener?.Id == "ActionXenoLunge" &&
                Vector2.DistanceSquared(here.Position, _xform.GetWorldPosition(target)) <= 25 &&
                ReadyAction(uid, "ActionXenoLunge") != null && HasPounceLane(uid, target))
            {
                keep = true;
                return false;
            }
        }

        float Injury(EntityUid marine) => _thresholds.TryGetThresholdForState(marine, MobState.Critical, out var limit)
            ? _damage.GetTotalDamage(marine).Float() / MathF.Max(1, limit.Value.Float()) : 0;
        var assigned = pressure.GetValueOrDefault(target);
        var current = Injury(target);
        // Once a marine is over the critical threshold their grace period
        // keeps them upright briefly. Let one attacker finish that exchange.
        if (assigned < (current >= 1 ? 1 : 2))
        {
            // A nearer support marine can already have two attackers. Do
            // not immediately undo a split while the other lane is clear.
            if (brain.SupportingMarine is {} second && pressure.GetValueOrDefault(second) >= 2 &&
                !TerminatingOrDeleted(second) && !_interaction.InRangeUnobstructed(uid, second, 1.6f))
                keep = true;
            return false;
        }
        var gap = Vector2.Distance(here.Position, _xform.GetWorldPosition(target));
        // Finish a wounded contact in reach instead of peeling away
        // just before a ready melee hit. Grace-period targets are covered above.
        if (current is >= 0.75f and < 1 && _melee.TryGetWeapon(uid, out _, out var weapon) &&
            gap <= _range.GetUserLightAttackRange(uid, target, weapon) && weapon.NextAttack <= now)
        {
            keep = true;
            return false;
        }
        var best = gap + 3.2f * Math.Min(2, assigned - 1) + (current >= 1 ? 4 : 0);
        EntityUid? replacement = null;
        foreach (var marine in _lookup.GetEntitiesInRange<MarineComponent>(here, 10))
        {
            var id = marine.Owner;
            if (id == target || !CanHunt(uid, id) || !_mob.IsAlive(id) || pressure.GetValueOrDefault(id) >= 2)
                continue;
            var position = _xform.GetMapCoordinates(id);
            var distance = Vector2.Distance(here.Position, position.Position);
            if (distance > gap + 4.5f || !_interaction.InRangeUnobstructed(uid, id, 10))
                continue;
            var injury = Injury(id);
            if (injury >= 1) continue;
            var score = distance + 1.2f * pressure.GetValueOrDefault(id) - injury * 2;
            if (brain.IncomingByMarine.TryGetValue(id, out var hits) && hits.Count > 0 &&
                now - hits[^1].Time < TimeSpan.FromSeconds(0.7))
                score -= 1.5f;
            // Avoid trading a clear melee lane for a long run around a window.
            if (score >= best || !_steering.CanMoveStraightTo(uid, position) && distance > gap + 1)
                continue;
            best = score;
            replacement = id;
        }
        if (replacement is not {} chosen)
            return false;
        group.FocusUntil = now + TimeSpan.FromSeconds(0.85);
        group.SplitFrom = target;
        group.SplitTo = chosen;
        brain.SupportingMarine = chosen;
        brain.SupportPosition = _xform.GetMapCoordinates(chosen);
        brain.SupportSeenUntil = now + TimeSpan.FromSeconds(2.5);
        return true;
    }

    // Only count shooters whose rounds actually connected and whose current
    // position is visible. The decision never reads the trial rifle targets.
    private bool BreakCrossfire(EntityUid uid, CMURunnerCombatComponent brain,
        EntityUid target, float gap, TimeSpan now)
    {
        if (!TryComp<CMUCasteCoordinationComponent>(uid, out var group) || !brain.TookHit ||
            now < group.NextBreak || brain.EscapePoint != null || brain.Ambush != null ||
            HasComp<XenoLeapingComponent>(uid) || HasComp<ActiveDoAfterComponent>(uid))
            return false;
        group.NextBreak = now + TimeSpan.FromSeconds(0.18);
        var guns = group.FiringLanes;
        guns.Clear();
        foreach (var (shooter, hits) in brain.IncomingByMarine)
        {
            if (hits.Count == 0 || now - hits[^1].Time > TimeSpan.FromSeconds(0.65) ||
                TerminatingOrDeleted(shooter) || !_mob.IsAlive(shooter) ||
                !_interaction.InRangeUnobstructed(uid, shooter, 10f))
                continue;
            guns.Add(_xform.GetMapCoordinates(shooter));
            if (guns.Count == 4) break;
        }
        if (guns.Count < 3 || !_thresholds.TryGetIncapThreshold(uid, out var limit))
            return false;
        var remaining = limit.Value.Float() - _damage.GetTotalDamage(uid).Float();
        var dps = IncomingRate(brain.IncomingHits, now);
        if (remaining > dps * 1.7f || gap <= 1.5f && _melee.TryGetWeapon(uid, out _, out var weapon) &&
            weapon.NextAttack <= now)
            return false;

        group.NextBreak = now + TimeSpan.FromSeconds(1.1);
        brain.UnderPressure = true;
        brain.RegroupUntil = now + TimeSpan.FromSeconds(0.45);
        brain.SurvivalSeconds = remaining / MathF.Max(1, dps);
        brain.IncomingDps = dps;
        brain.TookHit = false;
        brain.Decision = RunnerDecision.EvadingHit;
        brain.Exchange = ExchangeDecision.Withdraw;
        brain.CombatPosition = null;
        brain.NeedsNewApproach = true;
        brain.PlanReason = $"Break contact with {guns.Count} rifles before the next volley";
        BeginManeuver(uid, brain, target, now);
        if (brain.EscapePoint == null)
            return false;
        // AdvanceManeuver keeps steering every physics tick. FinishManeuver
        // wakes the brain on arrival or an invalid route. Give the first
        // turn time to clear the firing lane before chasing another swipe.
        brain.NextThink = now + TimeSpan.FromSeconds(brain.DestinationHasCover ? 1.35 : 0.75);
        return true;
    }
}
