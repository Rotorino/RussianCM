using System.Numerics;
using Content.Shared._RMC14.Xenonids.Projectile.Spit.Charge;
using Content.Shared.Movement.Components;
using Content.Shared.Weapons.Melee;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    // Estimate a short finish, not the entire lifetime of a removable coating.
    private static bool AcidCanFinish(UserAcidedComponent acid, float remaining)
    {
        if (!acid.Combo || acid.DamageEvery <= TimeSpan.Zero || acid.NextDamageAt >= acid.ExpiresAt) return false;
        var damage = acid.Damage;
        return remaining <= damage.GetTotal().Float() * Math.Min(6,
            Math.Ceiling((acid.ExpiresAt - acid.NextDamageAt) / acid.DamageEvery));
    }

    private bool TryVenatorPass(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, MapCoordinates threat, Vector2 velocity, float gap, float reach, TimeSpan now,
        float fraction, float enemy, bool crossfire, bool opening, EntityUid weaponId, MeleeWeaponComponent weapon)
    {
        if (kit.FollowUp is not {} blob || !kit.Attacks.TryGetValue(blob, out var blobRange))
            return false;

        var speed = MathF.Max(0.5f, Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed);
        var swing = MathF.Max(0, (float)(weapon.NextAttack - now).TotalSeconds);
        var tailRange = kit.Attacks.GetValueOrDefault("ActionXenoTailStab");
        // Start the approach on the preparation and spit ticks too. A
        // marine rushing the cast will close most of the distance for us.
        if (crossfire && gap > 3.5f && fraction >= 0.6f && kit.SequenceTarget == null &&
            gap <= kit.Attacks.GetValueOrDefault("ActionXenoVenatorCorrosiveSpit") &&
            ReadyAction(uid, "ActionXenoVenatorCorrosiveSpit") != null &&
            _steering.CanMoveStraightTo(uid, threat))
        {
            brain.Exchange = ExchangeDecision.Continue;
            TryCasteSequence(uid, brain, kit, target, gap, 0, now);
            if (CrossPursuit(uid, brain, threat, velocity, tailRange, swing, speed, now))
            {
                brain.PlanReason = "Cross the approach during the corrosive spit";
                brain.TookHit = false;
                brain.NextThink = now + _time.TickPeriod;
                return true;
            }
        }
        // The blob and claws use different cooldowns. Track the coated
        // lead through both attacks instead of backing out to spit range
        // or standing still on a knockdown while the partner fires.
        if (gap <= 3.5f && TryComp<UserAcidedComponent>(target, out var acid) && !AcidCanFinish(acid, enemy) &&
            (kit.SequenceTarget == target || acid.Combo) && _steering.CanMoveStraightTo(uid, threat))
        {
            brain.Exchange = ExchangeDecision.Continue;
            if (brain.EscapePoint != null || brain.Decision != RunnerDecision.Pressing)
                StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
            brain.PlanReason = "Move across the partner's lane while the acid takes hold";
            brain.TookHit = false;
            if (kit.SequenceTarget == target && ReadyAction(uid, blob) != null)
                TryCasteSequence(uid, brain, kit, target, gap, 0, now);
            if (_mob.IsAlive(target) && weapon.NextAttack <= now)
            {
                if (gap <= tailRange && ReadyAction(uid, "ActionXenoTailStab") != null)
                    TryCasteAction(uid, brain, target, "ActionXenoTailStab");
                else if (gap <= reach)
                    Slash(uid, brain, target, weaponId, weapon);
            }
            if (_mob.IsAlive(target))
                PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
            brain.NextThink = now + _time.TickPeriod;
            return true;
        }
        // Keep the coated target close enough for the blob without
        // spending its recharge walking directly at both pursuers.
        if (crossfire && gap > reach && gap <= blobRange && fraction > 0.45f &&
            kit.SequenceTarget == target &&
            ReadyAction(uid, blob) == null &&
            _steering.CanMoveStraightTo(uid, threat) &&
            CrossPursuit(uid, brain, threat, velocity, tailRange, swing, speed, now))
        {
            brain.Exchange = ExchangeDecision.Continue;
            brain.Decision = RunnerDecision.ClosingToStrike;
            brain.PlanReason = "Cross the approach while the acid blob recharges";
            brain.NextThink = now + _time.TickPeriod;
            brain.TookHit = false;
            return true;
        }
        // Follow the corrosive shot before the marines split.
        if (opening && gap > reach && fraction > 0.55f && (brain.IncomingDps == 0 || brain.SurvivalSeconds > 1) &&
            kit.SequenceTarget == target &&
            ReadyAction(uid, blob) == null && _steering.CanMoveStraightTo(uid, threat))
        {
            CloseBehindLead(uid, brain, target, reach, now, "Follow the corrosive shot while the blob recharges");
            return true;
        }
        // Stored acid shortens the first recharge to one second. Keep
        // the follow-up in range until the first incoming hit.
        if (opening && brain.IncomingDps == 0 && velocity.LengthSquared() < 0.36f &&
            now >= brain.PursuitUntil && kit.SequenceTarget == target && gap <= blobRange + 0.75f)
        {
            brain.Exchange = ExchangeDecision.Continue;
            brain.PlanReason = "Keep the coated marine in range of the blob";
            brain.NextThink = now + _time.TickPeriod;
            if (ReadyAction(uid, blob) != null && TryCasteSequence(uid, brain, kit, target, gap, 0, now))
                return true;

            if (brain.Decision != RunnerDecision.FollowingUp)
                StartAttackManeuver(uid, brain, RunnerDecision.FollowingUp);
            if (gap > blobRange - 0.25f)
                Move(uid, new EntityCoordinates(target, Vector2.Zero), blobRange - 0.35f);
            else
                _steering.Unregister(uid);
            return true;
        }
        return false;
    }
}
