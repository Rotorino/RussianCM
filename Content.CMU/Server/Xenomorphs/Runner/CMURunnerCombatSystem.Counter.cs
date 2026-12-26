using System.Numerics;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared.Weapons.Melee;
using Robust.Shared.Map;
using Robust.Shared.Maths;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    public const float CounterStep = 1.2f;

    private bool HandleRetreatOpening(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        Vector2 offset, bool clear, TimeSpan now)
    {
        var committed = brain.Decision == RunnerDecision.TakingOpening;
        if (!committed && now < brain.NextCounter)
            return false;
        // A sprint away can carry the Runner through the edge of pounce range between ordinary decisions.
        if (!committed && clear && TryComp<XenoLeapComponent>(uid, out var leap) &&
            MathF.Abs(offset.Length() - (float) leap.Range) <= 2f)
            brain.NextThink = now + TimeSpan.FromSeconds(0.06);

        if (clear && !brain.TookHit && !IsWatching(target, offset) && !HasComp<XenoLeapingComponent>(uid) &&
            (!committed || now < brain.CounterDeadline) &&
            _melee.TryGetWeapon(uid, out var weaponUid, out var weapon))
        {
            var reach = _range.GetUserLightAttackRange(uid, target, weapon);
            var distance = offset.Length();
            var step = distance - reach;
            // Allow a longer step from behind a marine. A wounded Runner only takes a hit already in reach.
            var maxStep = Vector2.Dot(brain.LastSeenFacing, Bearing(offset)) < 0 ? 2f : CounterStep;
            if (weapon.NextAttack <= now && (step <= 0 || step <= maxStep && _damage.GetTotalDamage(uid).Float() < brain.ShortPassDamage &&
                _steering.CanMoveStraightTo(uid, _xform.GetMapCoordinates(uid).Offset(-Bearing(offset) * (step + 0.05f)))))
            {
                if (!committed)
                {
                    StartAttackManeuver(uid, brain, RunnerDecision.TakingOpening);
                    brain.CounterDeadline = now + TimeSpan.FromSeconds(0.55);
                }
                if (step > 0)
                {
                    brain.NextThink = now + _time.TickPeriod;
                    Move(uid, new EntityCoordinates(target, Vector2.Zero), reach * 0.8f);
                    return true;
                }
                brain.RetreatSlashes += TurnAndSlash(uid, brain, target, offset, weaponUid, weapon);
                committed = true;
            }
            else if (!committed && step > maxStep && _damage.GetTotalDamage(uid).Float() < brain.ShortPassDamage &&
                     TryOpeningPounce(uid, brain, target, offset, true, now))
                return true;
        }
        if (committed)
            BreakAfterOpening(uid, brain, target, now);
        return committed;
    }

    private bool TryOpeningPounce(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        Vector2 offset, bool retreat, TimeSpan now)
    {
        if (!TryComp<XenoLeapComponent>(uid, out var leap))
            return false;
        var range = (float) leap.Range;
        var shortfall = offset.Length() - range;
        if (shortfall <= 0)
            return Launch(uid, brain, target, offset, retreat);
        if (shortfall > 2f || ReadyLeap(uid) == null || !HasPounceLane(uid, target) ||
            !_steering.CanMoveStraightTo(uid, _xform.GetMapCoordinates(uid).Offset(-Bearing(offset) * (shortfall + 0.1f))))
            return false;

        var state = retreat ? RunnerDecision.ClosingForRetreatPounce : RunnerDecision.ClosingForFlankPounce;
        if (brain.Decision != state)
        {
            StartAttackManeuver(uid, brain, state);
            brain.CounterDeadline = now + TimeSpan.FromSeconds(0.65);
        }
        brain.NextThink = now + _time.TickPeriod;
        Move(uid, new EntityCoordinates(target, Vector2.Zero), MathF.Max(0.1f, range - 0.25f));
        return true;
    }

    private void FinishRetreatPounce(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        Vector2 offset, bool clear, TimeSpan now)
    {
        // Only follow up a native leap contact with this marine. A miss ends the pass.
        if (HasComp<XenoLeapingComponent>(uid))
            return;
        if (!brain.TookHit && clear && TryComp<XenoLeapComponent>(uid, out var leap) &&
            leap.LastHit == target && leap.LastHitAt >= brain.LeapStartedAt &&
            _melee.TryGetWeapon(uid, out var weaponUid, out var weapon) && weapon.NextAttack <= now &&
            offset.Length() <= _range.GetUserLightAttackRange(uid, target, weapon))
            brain.RetreatSlashes += TurnAndSlash(uid, brain, target, offset, weaponUid, weapon);
        BreakAfterOpening(uid, brain, target, now);
    }

    private bool HandleCornerCounter(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        Vector2 offset, Vector2 velocity, bool clear, bool escaping, TimeSpan now)
    {
        var waiting = brain.Decision == RunnerDecision.LettingMarinePass;
        var committed = brain.Decision == RunnerDecision.Countering;
        if (!waiting && !committed && (now >= brain.CounterWindowUntil || !(escaping || brain.Decision is
                RunnerDecision.BreakingPursuit or RunnerDecision.HoldingCover or RunnerDecision.Recovering or
                RunnerDecision.WaitingForOpening or RunnerDecision.AdjustingCover or RunnerDecision.Flanking or RunnerDecision.Closing)))
            return false;

        var direction = Bearing(velocity);
        var along = Vector2.Dot(offset, direction);
        var lateral = MathF.Abs(direction.X * offset.Y - direction.Y * offset.X);
        var speed = velocity.Length();
        var runningPast = speed > 1.2f && Vector2.Dot(direction, brain.ChaseHeading) > 0.55f;
        var distance = offset.Length();
        if (!brain.TookHit && !HasComp<XenoLeapingComponent>(uid) &&
            _melee.TryGetWeapon(uid, out var weaponUid, out var weapon))
        {
            var reach = _range.GetUserLightAttackRange(uid, target, weapon);
            if (distance <= reach + CounterStep)
            {
                brain.NextThink = now + (waiting || committed ? _time.TickPeriod : TimeSpan.FromSeconds(0.06));
                // Brake on a near miss while the marine is still approaching. Keep a hard
                // deadline so a stop or a turn cannot pin the Runner here.
                if (!committed && runningPast && along > 0 && along / speed <= (waiting ? 0.55f : 0.40f) &&
                    (waiting || lateral > 0.5f) && lateral <= reach + 0.35f && (!waiting || now < brain.CounterDeadline) &&
                    weapon.NextAttack <= now + TimeSpan.FromSeconds(along / speed))
                {
                    if (!waiting)
                    {
                        StartAttackManeuver(uid, brain, RunnerDecision.LettingMarinePass);
                        brain.CounterDeadline = now + TimeSpan.FromSeconds(0.65);
                    }
                    return true;
                }

                // Check which side of the moving marine the Runner occupies now. A wide
                // moving flank need never cross the tile where pursuit was first observed.
                var passed = runningPast && along <= 0;
                var finishing = committed && now < brain.CounterDeadline && (runningPast || speed <= 1.2f);
                if (clear && weapon.NextAttack <= now && !IsWatching(target, offset) && (committed ? finishing : passed) &&
                    (distance <= reach || _steering.CanMoveStraightTo(uid,
                        _xform.GetMapCoordinates(uid).Offset(-Bearing(offset) * (distance - reach + 0.05f)))))
                {
                    if (!committed)
                    {
                        StartAttackManeuver(uid, brain, RunnerDecision.Countering);
                        brain.CounterDeadline = now + TimeSpan.FromSeconds(0.45);
                        brain.NextCounter = now + brain.BreakContactTime * 2;
                    }
                    if (distance > reach)
                    {
                        Move(uid, new EntityCoordinates(target, Vector2.Zero), reach * 0.8f);
                        return true;
                    }
                    brain.CounterSlashes += TurnAndSlash(uid, brain, target, offset, weaponUid, weapon);
                    committed = true;
                }
            }
        }
        if (!waiting && !committed) return false;

        BreakAfterOpening(uid, brain, target, now);
        return true;
    }

    private int TurnAndSlash(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        Vector2 offset, EntityUid weaponUid, MeleeWeaponComponent weapon)
    {
        brain.PassBearing = Bearing(offset);
        _xform.SetWorldRotation(uid, Angle.FromWorldVec(-offset));
        brain.PassHits = 0;
        var before = brain.LandedSlashes;
        Slash(uid, brain, target, weaponUid, weapon);
        return brain.LandedSlashes - before;
    }

    private void BreakAfterOpening(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target, TimeSpan now)
    {
        brain.CounterWindowUntil = default;
        brain.NextCounter = now + brain.BreakContactTime * 2;
        brain.NeedsNewApproach = true;
        brain.PassHits = 0;
        brain.PassBearing = Vector2.Zero;
        BeginManeuver(uid, brain, target, now, counterExit: true);
    }

    private void StartAttackManeuver(EntityUid uid, CMURunnerCombatComponent brain, RunnerDecision state)
    {
        var adjusting = brain.Decision == RunnerDecision.AdjustingCover;
        ClearManeuver(brain);
        if (state != RunnerDecision.MovingBehindCover)
            brain.ScreenedExit = null;
        _steering.Unregister(uid);
        brain.Decision = state;
        if (adjusting)
            _speed.RefreshMovementSpeedModifiers(uid);
    }
}
