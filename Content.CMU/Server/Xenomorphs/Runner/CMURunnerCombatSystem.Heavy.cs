using System.Numerics;
using Content.Shared.DoAfter;
using Content.Shared.Stunnable;
using Content.Shared.Weapons.Melee;
using Robust.Shared.Map;
using Robust.Shared.Maths;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    // Spit restores shield on a hit. Spray and tail have their own
    // cooldowns, so an advancing pair gives us time to layer all three
    // before the first claw. Save the dash for a break in contact.
    private void PressPraetorian(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, MapCoordinates threat, Vector2 velocity, float gap, float reach, float speed,
        float swing, TimeSpan now, EntityUid weaponId, MeleeWeaponComponent weapon)
    {
        if (brain.EscapePoint != null || brain.Decision != RunnerDecision.Pressing)
            StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
        brain.Exchange = ExchangeDecision.Continue;
        brain.TookHit = false;
        brain.NextThink = now + _time.TickPeriod;
        brain.PlanReason = "Stack acid between moving claw strikes";

        if (gap > 0.25f)
            TryCasteAction(uid, brain, target, "ActionXenoSpitPraetorian");
        if (!_mob.IsAlive(target))
            return;

        if (gap <= kit.Attacks["ActionXenoSprayAcidPraetorian"])
            TryCasteAction(uid, brain, target, "ActionXenoSprayAcidPraetorian");
        if (!_mob.IsAlive(target) || HasComp<ActiveDoAfterComponent>(uid))
            return;

        if (weapon.NextAttack <= now && gap <= kit.Attacks["ActionXenoTailStab"] &&
            !TryCasteAction(uid, brain, target, "ActionXenoTailStab") && gap <= reach)
            Slash(uid, brain, target, weaponId, weapon);

        if (_mob.IsAlive(target) &&
            !CrossPursuit(uid, brain, threat, velocity, reach, swing, speed, now, HasComp<StunnedComponent>(target)))
            PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
    }

    private void PressHeavyContact(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, MapCoordinates here, MapCoordinates threat, float gap, float reach, bool supportOpen,
        TimeSpan now, EntityUid weaponId, MeleeWeaponComponent weapon)
    {
        brain.Exchange = ExchangeDecision.Continue;
        brain.Disengaging = false;
        brain.TookHit = false;
        if (brain.EscapePoint != null || brain.Decision != RunnerDecision.Pressing)
            StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
        brain.NextThink = now + _time.TickPeriod;

        var queen = kit.Opener?.Id == "ActionXenoScreech";
        if (queen)
        {
            brain.PlanReason = "Step onto the marine between claw strikes";
            // The Queen only gains Screech and Spit on maturity.
            if (gap <= kit.Attacks["ActionXenoScreech"])
                TryCasteAction(uid, brain, target, "ActionXenoScreech");
            TryCasteAction(uid, brain, target, "ActionXenoQueenSpit");
            if (gap <= 2 && now >= kit.NextPreparation && !_weeds.IsOnWeeds(uid))
            {
                var planted = TryCasteAction(uid, brain, uid, "ActionXenoPlantWeeds");
                kit.NextPreparation = now + TimeSpan.FromSeconds(planted ? 8 : 1);
            }
        }
        else
        {
            brain.PlanReason = "Close for a stomp and follow the knockback";
            // Present the armored crest to the other shooter while the
            // lead is down. Keep pursuing the wounded marine.
            var source = supportOpen && HasComp<StunnedComponent>(target) ? brain.SupportPosition : threat;
            var facing = source.Position - here.Position;
            if (facing.LengthSquared() > 0.001f)
                _xform.SetWorldRotation(uid, Angle.FromWorldVec(facing));
        }

        // Take the hit before Stomp can push the target out of reach.
        if (_mob.IsAlive(target) && weapon.NextAttack <= now && gap <= kit.Attacks["ActionXenoTailStab"] &&
            !TryCasteAction(uid, brain, target, "ActionXenoTailStab") && gap <= reach)
            Slash(uid, brain, target, weaponId, weapon);
        if (!_mob.IsAlive(target))
            return;

        if (!queen)
        {
            // Catch the pair together or close tightly enough to follow a
            // single hit. Fling the other marine away from the fight.
            if (gap <= kit.Attacks["ActionXenoStomp"] && (gap <= 0.85f ||
                brain.SupportingMarine != null && here.InRange(brain.SupportPosition, 2.7f)))
                TryCasteAction(uid, brain, target, "ActionXenoStomp");
            if (supportOpen && brain.SupportingMarine is {} partner &&
                here.InRange(brain.SupportPosition, kit.Attacks["ActionXenoFling"]) &&
                !HasComp<StunnedComponent>(partner))
                TryCasteAction(uid, brain, partner, "ActionXenoFling");
        }

        // The Queen's step needs physical overlap. Stopping at claw
        // range also leaves a knocked-back marine room to escape.
        if (_mob.IsAlive(target))
            Move(uid, _xform.GetMoverCoordinates(target), 0.1f, immediate: true);
    }
}
