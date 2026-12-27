using System.Numerics;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared.Mobs;
using Content.Shared.Movement.Components;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMUCasteCoordinationComponent
{
    public EntityUid? BreachTarget;
    public TimeSpan NextBreachCheck;
    public int BreachCount;
    public float BreachDamage, BreachCost;
}

public sealed partial class CMURunnerCombatSystem
{
    // Price a short, shared attack window. A nearby body is not support
    // unless it has the same focus, a clear attack and time to get there.
    private void AssessBreach(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a, TimeSpan now)
    {
        if (now < a.NextBreachCheck && (a.BreachTarget == null || brain.Target == a.BreachTarget)) return;
        a.NextBreachCheck = now + TimeSpan.FromSeconds(.18);
        a.BreachTarget = null;
        a.BreachCount = 0;
        a.BreachCost = a.BreachDamage = 0;
        if (brain.Target is not {} target || TerminatingOrDeleted(target) || !_mob.IsAlive(target) || !CanHunt(uid, target) ||
            brain.EscapePoint != null || brain.Disengaging || a.BreakApproach || a.Withdrawing ||
            a.StagingGas || a.BatteryDuty || a.Finish != null || a.Guarding != null ||
            !IsFrontliner(uid) && !IsRunner(uid) || !AvailableFighter(uid, a, a.Nest) ||
            !_interaction.InRangeUnobstructed(uid, target, 7) ||
            !_thresholds.TryGetThresholdForState(target, MobState.Critical, out var critical) ||
            !_thresholds.TryGetIncapThreshold(uid, out var health)) return;

        var at = _xform.GetMapCoordinates(target);
        var rifles = EstimateOpposition(uid, brain, now);
        var incoming = IncomingRate(brain.IncomingHits, now);
        if (rifles < 2 && incoming == 0) return;
        if (!Contribution(uid, brain, out var arrival, out var damage)) return;
        var count = 1;
        var support = 0;
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(at, 7))
        {
            var id = ally.Owner;
            var mate = ally.Comp;
            if (uid == id || mate.Withdrawing || mate.BreakApproach || mate.Escort != null ||
                !AvailableFighter(id, mate, a.Nest) || !_coordinationHive.FromSameHive(uid, id) ||
                !TryComp<CMURunnerCombatComponent>(id, out var other) || other.Disengaging ||
                other.EscapePoint != null || _flames.IsOnFire(id) || HasComp<XenoRestingComponent>(id) ||
                WoundFraction(id) >= .45f) continue;
            if (mate.VolleyTarget == target && mate.VolleyUntil > now && mate.VolleyHit) support++;
            if (other.Target != target && mate.Strike?.Focus != target ||
                !IsFrontliner(id) && !IsRunner(id) || !_interaction.InRangeUnobstructed(id, target, 7) ||
                !Contribution(id, other, out var eta, out var hit) || Math.Abs(eta - arrival) > .85f) continue;
            damage += hit;
            if (++count == 5) break;
        }
        if (count < 2) return;
        var remaining = Math.Max(1, critical.Value.Float() - _damage.GetTotalDamage(target).Float());
        // Estimate a second swing only for a group that can tie up the
        // shooters. Never discount fire that is actually hitting this xeno.
        var force = count + Math.Min(1, support);
        var output = damage * (force >= rifles ? 1.45f : 1f);
        var rate = Math.Max(incoming, rifles * 75f / Math.Min(2.2f, 1 + .4f * (force - 1)));
        var escape = a.ExitPreview != null && now - a.PreviewAt < TimeSpan.FromSeconds(1.5)
            ? a.ReturnCost : rate * (.45f + arrival * .5f) / health.Value.Float();
        var cost = WoundFraction(uid) + rate * (arrival + .3f) / health.Value.Float() + escape;
        a.BreachCount = count;
        a.BreachDamage = output;
        a.BreachCost = cost;
        if (cost >= .80f || count == 2 && output < remaining || force + 1 < rifles ||
            output < remaining * .75f || a.RefusedEntry && now - a.PreviewAt < TimeSpan.FromSeconds(1.5))
            return;
        a.BreachTarget = target;

        bool Contribution(EntityUid fighter, CMURunnerCombatComponent plan, out float eta, out float hit)
        {
            eta = hit = 0;
            if (!_melee.TryGetWeapon(fighter, out _, out var weapon) ||
                !_thresholds.TryGetIncapThreshold(fighter, out var limit) ||
                !TryComp<MovementSpeedModifierComponent>(fighter, out var move)) return false;
            var here = _xform.GetMoverCoordinates(fighter);
            var end = _xform.GetMoverCoordinates(target);
            if (here.EntityId != end.EntityId) return false;
            var delta = end.Position - here.Position;
            var gap = delta.Length();
            var walk = Math.Max(0, gap - 1.1f);
            var (layer, mask) = _physics.GetHardCollision(fighter);
            if (walk > 0 && !ClearReturnStep(fighter, here, here.Offset(Bearing(delta) * walk), layer, mask))
                return false;
            eta = Math.Max((float) (weapon.NextAttack - now).TotalSeconds, walk / Math.Max(1, move.CurrentSprintSpeed));
            if (gap > 2 && CanStrikeNow(fighter, target, now)) eta = Math.Min(eta, .4f);
            if (eta > 1.35f || WoundFraction(fighter) +
                IncomingRate(plan.IncomingHits, now) * (eta + .4f) / limit.Value.Float() > .68f) return false;
            hit = weapon.Damage.GetTotal().Float();
            return hit > 0;
        }
    }

    private bool PressBreach(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        Vector2 offset, Vector2 velocity, TimeSpan now)
    {
        if (!TryComp<CMUCasteCoordinationComponent>(uid, out var a) || a.BreachTarget != target ||
            a.Withdrawing || a.BreakApproach || a.Pincer != null || a.Guarding != null ||
            !AvailableFighter(uid, a, a.Nest) || HasComp<XenoLeapingComponent>(uid) ||
            !_melee.TryGetWeapon(uid, out var weaponId, out var weapon)) return false;
        brain.Exchange = ExchangeDecision.Continue;
        var gap = offset.Length();
        if (gap <= _range.GetUserLightAttackRange(uid, target, weapon) && weapon.NextAttack <= now)
        {
            Slash(uid, brain, target, weaponId, weapon);
            brain.Decision = RunnerDecision.Pressing;
        }
        else if (TryComp<CMUCasteCombatComponent>(uid, out var kit) &&
                 UseCasteKit(uid, brain, kit, target, offset, velocity, now))
        {
            brain.Decision = RunnerDecision.UsingCasteAbility;
        }
        else
        {
            if (a.BreakApproach) return false;
            PositionForContact(uid, brain, target, velocity, _range.GetUserLightAttackRange(uid, target, weapon), 0, now, false);
            brain.Decision = RunnerDecision.ClosingToStrike;
        }
        brain.PlanReason = "Commit together while the pack can break the rifle line";
        return true;
    }
}
