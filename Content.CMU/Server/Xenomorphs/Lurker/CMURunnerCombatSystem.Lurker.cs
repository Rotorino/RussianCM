using System.Numerics;
using Content.Server.CMU14.Xenomorphs.Lurker;
using Content.Shared._RMC14.Xenonids.Flurry;
using Content.Shared._RMC14.Xenonids.Headbite;
using Content.Shared._RMC14.Xenonids.Invisibility;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Stab;
using Content.Shared.StatusEffect;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private StatusEffectQuerySystem _status = default!;

    private bool CanHunt(EntityUid uid, EntityUid target) =>
        _mob.IsAlive(target) || _mob.IsCritical(target) && HasComp<XenoHeadbiteComponent>(uid);

    private bool HandleLurkerContact(EntityUid uid, CMULurkerCombatComponent hunter, CMURunnerCombatComponent brain,
        EntityUid target, Vector2 offset, Vector2 marineVelocity, bool clear, TimeSpan now)
    {
        if (now < hunter.HeadbiteUntil)
            return true;
        if (HasComp<XenoLeapingComponent>(uid))
            return false;

        var distance = offset.Length();
        if (!hunter.Vampire && distance > 2f && !HasComp<XenoActiveInvisibleComponent>(uid) &&
            brain.LastSeen != null && now - brain.SeenAt < TimeSpan.FromSeconds(2))
            TryCasteAction(uid, brain, target, "ActionXenoTurnInvisible");

        if (!clear || brain.TookHit)
            return false;
        if (hunter.Vampire && (_mob.IsCritical(target) || _status.HasStatusEffect(target, "Unconscious")) &&
            ReadyAction(uid, "ActionXenoHeadbite") != null)
        {
            if (distance > 1.45f)
            {
                ClearManeuver(brain);
                brain.Decision = RunnerDecision.Closing;
                Move(uid, new EntityCoordinates(target, Vector2.Zero), 0.85f);
                return true;
            }
            StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
            if (_physics.GetMapLinearVelocity(uid).LengthSquared() > 0.04f)
                return true;
            if (TryCasteAction(uid, brain, target, "ActionXenoHeadbite"))
            {
                hunter.HeadbiteUntil = now + Comp<XenoHeadbiteComponent>(uid).HeadbiteDelay;
                return true;
            }
        }

        var attacking = brain.Decision is RunnerDecision.Searching or RunnerDecision.Leaping or RunnerDecision.Closing or
            RunnerDecision.Pressing or RunnerDecision.Flanking or RunnerDecision.ClosingToStrike;
        if (!attacking)
        {
            // A jab creates space. Use it on a closing pursuer, then take the exit it opened.
            if (hunter.Vampire && now >= brain.NextCounter && distance <= 2.5f &&
                brain.Decision is (RunnerDecision.BreakingPursuit or RunnerDecision.SeekingCover or RunnerDecision.EvadingTurn) &&
                Vector2.Dot(marineVelocity, Bearing(offset)) > 1f && TryCasteAction(uid, brain, target, "ActionXenoTailJab"))
            {
                BreakAfterOpening(uid, brain, target, now);
                return true;
            }
            return false;
        }

        var landed = brain.Decision == RunnerDecision.Leaping && TryComp<XenoLeapComponent>(uid, out var leap) &&
            leap.LastHit == target && leap.LastHitAt >= brain.LeapStartedAt;
        if (!_melee.TryGetWeapon(uid, out var weaponUid, out var weapon))
            return false;

        var reach = _range.GetUserLightAttackRange(uid, target, weapon);
        var watched = IsWatching(target, offset);
        if (!landed && watched && now >= brain.NextCounter && distance > reach &&
            TryComp<XenoLeapComponent>(uid, out var jump) && distance <= (float) jump.Range &&
            (hunter.Vampire ? Vector2.Dot(marineVelocity, Bearing(offset)) < -1f :
                HasComp<XenoActiveInvisibleComponent>(uid) && distance <= (float) jump.Range * 0.8f) &&
            Launch(uid, brain, target, offset, false))
            return true;
        if (!hunter.Vampire)
        {
            if (watched && !landed && !brain.BrokePair)
                return false;
            if (brain.BrokePair && distance <= reach && weapon.NextAttack <= now)
                return false; // Let the contact planner slash and keep moving on the same tick.
            if (landed && distance <= reach && weapon.NextAttack <= now)
            {
                StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
                Slash(uid, brain, target, weaponUid, weapon);
                return true;
            }
            if (distance <= (float) Comp<XenoTailStabComponent>(uid).TailRange && weapon.NextAttack <= now &&
                TryCasteAction(uid, brain, target, "ActionXenoTailStab"))
                return true;
            return false;
        }

        var flurryRange = Comp<XenoFlurryComponent>(uid).Range;
        // The jab knocks its victim away. Take the healing swing first when already wounded and inside its arc.
        if (distance <= flurryRange && _damage.GetTotalDamage(uid) > 0 &&
            TryCasteAction(uid, brain, target, "ActionXenoFlurry"))
            return true;
        if (distance <= 2.5f && TryCasteAction(uid, brain, target, "ActionXenoTailJab"))
            return true;
        return distance <= flurryRange && TryCasteAction(uid, brain, target, "ActionXenoFlurry");
    }
}
