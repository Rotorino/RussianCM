using System.Numerics;
using Content.Shared.Stunnable;
using Content.Shared.Weapons.Melee;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    private bool TryDefenderPass(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, MapCoordinates threat, Vector2 velocity, float gap, float reach, float speed, TimeSpan now,
        float fraction, float survival, EntityUid weaponId, MeleeWeaponComponent weapon)
    {
        if (gap > 6.5f || gap > reach && !_steering.CanMoveStraightTo(uid, threat) ||
            gap > reach && (brain.Disengaging || survival < (gap - reach) / speed))
            return false;

        var pair = brain.SupportingMarine != null;
        var steel = kit.Preparation?.Id == "ActionXenoSoak";
        const string charge = "ActionXenoHeadbutt";
        const string slam = "ActionXenoTailSlam";
        const string sweep = "ActionXenoTailSweep";

        // Close before the support marine has time to spread out. Soak
        // and Headbutt have independent cooldowns on the Steelcrest.
        if (pair && steel && now >= kit.NextPreparation && TryCasteAction(uid, brain, uid, "ActionXenoSoak"))
            kit.NextPreparation = now + TimeSpan.FromSeconds(8);

        if (pair && kit.SequenceTarget == null && fraction > 0.45f &&
            ReadyAction(uid, charge) != null && ReadyAction(uid, steel ? slam : sweep) != null)
        {
            if (gap > kit.Attacks[charge])
            {
                CloseBehindLead(uid, brain, target, reach, now, "Headbutt before the marines separate");
                return true;
            }
            if (TryCasteAction(uid, brain, target, charge))
            {
                kit.SequenceTarget = target;
                kit.SequenceUntil = now + TimeSpan.FromSeconds(1.2);
            }
        }

        if (pair && kit.SequenceTarget == target)
        {
            brain.Exchange = ExchangeDecision.Continue;
            brain.TookHit = false;
            brain.NextThink = now + _time.TickPeriod;
            brain.PlanReason = steel ? "Slam after the headbutt" : "Catch both marines in the sweep";
            if (!steel && weapon.NextAttack <= now && gap <= reach)
                Slash(uid, brain, target, weaponId, weapon);
            if (!_mob.IsAlive(target))
                return true;

            if ((steel || gap > reach) && gap <= kit.Attacks[slam] && weapon.NextAttack <= now &&
                TryCasteAction(uid, brain, target, slam) && steel)
                kit.SequenceTarget = null;
            if (!_mob.IsAlive(target))
                return true;

            if (!steel && ApproachSweep(uid, brain, kit, target, threat, gap, now))
                return true;

            Move(uid, _xform.GetMoverCoordinates(target), 0.2f, immediate: true);
            return true;
        }

        // Once the pair splits, never wait in the open for a second
        // sweep. Follow the knockback and use each recovered attack.
        if (gap > 5 || pair && ReadyAction(uid, charge) != null && !brain.AbilityUses.ContainsKey(charge))
            return false;

        var stunned = HasComp<StunnedComponent>(target);
        brain.Exchange = ExchangeDecision.Continue;
        brain.Disengaging = false;
        brain.TookHit = false;
        if (brain.EscapePoint != null || brain.Decision != RunnerDecision.Pressing)
            StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
        brain.PlanReason = "Follow the knockback with claws and tail slams";
        brain.NextThink = now + _time.TickPeriod;
        if (!steel && gap <= 1.5f && !stunned)
            TryCasteAction(uid, brain, target, sweep);
        if (_mob.IsAlive(target) && weapon.NextAttack <= now && gap <= kit.Attacks[slam] &&
            !TryCasteAction(uid, brain, target, slam) && gap <= reach)
            Slash(uid, brain, target, weaponId, weapon);
        if (_mob.IsAlive(target) && gap <= kit.Attacks[charge] && !stunned)
            TryCasteAction(uid, brain, target, charge);
        if (!_mob.IsAlive(target))
            return true;

        var recovery = MathF.Max(0, (float)(weapon.NextAttack - now).TotalSeconds);
        if (pair || !CrossPursuit(uid, brain, threat, velocity, reach, recovery, speed, now, stunned))
            PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
        return true;
    }

    private bool ApproachSweep(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, MapCoordinates lead, float gap, TimeSpan now)
    {
        var here = _xform.GetMapCoordinates(uid);
        var partner = brain.SupportPosition;
        // Aim slightly past the midpoint because the covering marine
        // is moving away. Give up the double hit if the gap opens.
        var together = gap < 1.3f && brain.DamageEvents > 0 && here.InRange(partner, 3.45f) &&
                       lead.InRange(partner, 2.8f) && kit.SequenceUntil - now > TimeSpan.FromSeconds(0.25);
        if (gap <= 1.5f && (here.InRange(partner, 1.47f) || !together && gap <= 1.2f || gap < 0.25f) &&
            TryCasteAction(uid, brain, target, "ActionXenoTailSweep"))
        {
            kit.SequenceTarget = null;
            return false;
        }

        if (!together)
            return false;

        var focus = lead.Offset((partner.Position - lead.Position) * 0.6f);
        if (!_steering.CanMoveStraightTo(uid, focus))
            return false;

        Move(uid, _xform.ToCoordinates(_xform.GetMoverCoordinates(uid).EntityId, focus), 0.1f, immediate: true);
        return true;
    }
}
