using System.Numerics;
using Content.Server._RMC14.Xenonids.Despoiler;
using Content.Shared._RMC14.Xenonids.Despoiler;
using Content.Shared._RMC14.Xenonids.Charge;
using Content.Shared.CMU14.Threats.Mobs.Xeno.Caste.Bull;
using Content.Shared.Actions;
using Content.Shared.Actions.Components;
using Content.Shared.DoAfter;
using Content.Server.NPC.Components;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Spray;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private XenoDespoilerAcidBarrageSystem _barrage = default!;

    private bool HandleCasteContact(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, Vector2 offset, Vector2 velocity, bool visible, TimeSpan now)
    {
        if (HasComp<XenoLeapingComponent>(uid) ||
            brain.Decision is (RunnerDecision.UsingCasteAbility or RunnerDecision.Preparing) && HasComp<ActiveDoAfterComponent>(uid))
            return true;
        if (TryComp<XenoDespoilerChargingBarrageComponent>(uid, out var charge))
        {
            if (!visible || brain.TookHit)
                return false;
            if ((now - charge.StartedAt).TotalSeconds >= Math.Clamp(offset.Length() * 0.20f, 0.45f, 1.2f))
                _barrage.ReleaseCharge(uid, GetNetCoordinates(_xform.GetMoverCoordinates(target)));
            return true;
        }
        if (kit.FiringDistance > 0 && HandleRangedCover(uid, brain, kit, target, visible, now))
            return true;
        if (!visible || ((brain.TookHit || now < brain.NextCounter) &&
                brain.Exchange is not (ExchangeDecision.Continue or ExchangeDecision.Finish)) ||
            brain.EscapePoint != null && now < brain.RetreatUntil)
            return false;

        return UseCasteKit(uid, brain, kit, target, offset, velocity, now) ||
            HoldCastePosition(uid, brain, kit, target, offset, velocity, now);
    }

    private bool UseCasteKit(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, Vector2 offset, Vector2 velocity, TimeSpan now)
    {
        var distance = offset.Length();
        if (TryCasteSequence(uid, brain, kit, target, distance, Vector2.Dot(velocity, Bearing(offset)), now))
            return true;
        if (now >= kit.NextAbility)
        {
            foreach (var (action, maxRange) in kit.Attacks)
            {
                if (distance > maxRange || !UsefulAttack(uid, target, action) || !TryCasteAction(uid, brain, target, action))
                    continue;

                StartAttackManeuver(uid, brain, RunnerDecision.UsingCasteAbility);
                brain.PassBearing = Bearing(offset);
                kit.NextAbility = now + TimeSpan.FromSeconds(0.45);
                // A channel needs stillness. A ranged attacker can use the reload to change position.
                if (HasComp<XenoDespoilerArmedBarrageComponent>(uid))
                    _barrage.StartCharge(uid, GetNetCoordinates(_xform.GetMoverCoordinates(target)));
                else if (kit.FiringDistance > 0 && distance > 2 && maxRange > 3 &&
                    !HasComp<ActiveDoAfterComponent>(uid))
                {
                    kit.FiringUntil = now + TimeSpan.FromSeconds(kit.Stance == CasteStance.Artillery ? 4 : 2.2);

                }
                return true;
            }
        }
        return false;
    }

    private bool TryCasteAction(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target, string id,
        EntityCoordinates? destination = null)
    {
        // A tail stab spends the melee cooldown on the nearest body in
        // its path. Use a targeted claw if a body would catch the tail.
        if (id is "ActionXenoTailStab" or "ActionXenoTailSlam" or "ActionXenoTailStabBoiler" or "ActionXenoTailStabCorrosive" &&
            brain.DownedMarine is {} down && down != target && !TerminatingOrDeleted(down) &&
            !_mob.IsAlive(down) && InterceptsLane(_xform.GetWorldPosition(uid),
                _xform.GetWorldPosition(target), _xform.GetWorldPosition(down)))
            return false;
        if (id == "ActionXenoBombard" && (!CanHoldBombard(uid, brain) ||
            destination == null && TryComp<CMUCasteCoordinationComponent>(uid, out var batteryPlan) &&
            batteryPlan.Nest != null)) return false;
        if (ReadyAction(uid, id) is not {} action || _actions.GetEvent(action) is not {} ev)
            return false;
        if (id == "ActionXenoAcidBall" && !CanChargeBall(uid, brain)) return false;
        if (ev is CMUXenoBullChargeActionEvent mode && TryComp<CMUXenoBullChargeComponent>(uid, out var bull) &&
            mode.Mode == bull.Mode || id == "ActionXenoToggleCharging" && HasComp<ActiveXenoToggleChargingComponent>(uid))
            return false;
        switch (ev)
        {
            case WorldTargetActionEvent world:
                var coordinates = destination ?? _xform.GetMoverCoordinates(target);
                var targeting = Comp<WorldTargetActionComponent>(action.Owner);
                if (!_actions.ValidateWorldTarget(uid, coordinates, (action.Owner, targeting)))
                    return false;
                // The native spray stops at the selected tile. Extend the line
                // through the lead marine when the second is directly behind it.
                if (destination == null && id is "ActionXenoSprayAcidBoiler" or "ActionXenoSprayAcid" &&
                    brain.SupportingMarine is {} partner && partner != target &&
                    !TerminatingOrDeleted(partner) && _mob.IsAlive(partner))
                {
                    var start = _xform.GetMapCoordinates(uid);
                    var end = _xform.GetMapCoordinates(partner);
                    var through = _xform.GetMoverCoordinates(partner);
                    if (start.MapId == end.MapId && InterceptsLane(start.Position, end.Position, _xform.GetWorldPosition(target)) &&
                        !HasBallisticCover(start, end) && _actions.ValidateWorldTarget(uid, through, (action.Owner, targeting)))
                        coordinates = through;
                }
                // Catch the pursuer before our exit takes us around a corner.
                // Leave enough room for it to step onto the snare and keep
                // the crossing inside the follow-up's range.
                if (id == "ActionXenoDeployTraps" && brain.SupportingMarine != null)
                {
                    var origin = _xform.GetMapCoordinates(uid);
                    var delta = _xform.GetWorldPosition(target) - origin.Position;
                    if (delta.LengthSquared() > 16)
                    {
                        var crossing = origin.Offset(Bearing(delta) * MathF.Min(3.2f, delta.Length() - 1.5f));
                        var trap = _xform.ToCoordinates(coordinates.EntityId, crossing);
                        if (_actions.ValidateWorldTarget(uid, trap, (action.Owner, targeting)) &&
                            _steering.CanMoveStraightTo(uid, crossing))
                            coordinates = trap;
                    }
                }
                // Lead free-flying spit only. Native entity selection and action validation still apply.
                if (ev is Content.Shared._RMC14.Xenonids.Venator.XenoVenatorSpitActionEvent ||
                    id is "ActionXenoSpit" or "ActionXenoSlowingSpit" or "ActionXenoScatteredSpit" or "ActionXenoBoneChips" or
                        "ActionXenoToxicSpit" or "ActionXenoVenatorCorrosiveSpit" or "ActionXenoQueenSpit")
                {
                    var victim = _xform.GetMapCoordinates(target);
                    var distance = Vector2.Distance(_xform.GetWorldPosition(uid), victim.Position);
                    var speed = ev is Content.Shared._RMC14.Xenonids.Venator.XenoVenatorSpitActionEvent venator
                        ? MathF.Max(1, venator.Speed)
                        : id switch { "ActionXenoQueenSpit" => 40f, "ActionXenoBoneChips" => 20f, _ => 30f };
                    var travel = MathF.Min(distance / speed, 0.3f);
                    var aim = victim.Offset(_physics.GetMapLinearVelocity(target) * travel);
                    var lead = _xform.ToCoordinates(coordinates.EntityId, aim);
                    if (_actions.ValidateWorldTarget(uid, lead, (action.Owner, targeting)) &&
                        !HasBallisticCover(_xform.GetMapCoordinates(uid), aim))
                        coordinates = lead;
                }
                world.Entity = null;
                if (TryComp<EntityTargetActionComponent>(action.Owner, out var entityTarget))
                {
                    if (!_actions.ValidateEntityTarget(uid, target, (action.Owner, entityTarget)))
                        return false;
                    world.Entity = target;
                }
                world.Target = coordinates;
                break;
            case EntityTargetActionEvent entity:
                if (!_actions.ValidateEntityTarget(uid, target, (action.Owner, Comp<EntityTargetActionComponent>(action.Owner))))
                    return false;
                entity.Target = target;
                break;
        }
        if (target != uid && destination == null &&
            id is "ActionXenoLunge" or "ActionXenoAssault" or "ActionXenoLeap" or "ActionXenoDash" &&
            !CanReturnFromAttack(uid, brain, target)) return false;
        var busy = HasComp<ActiveDoAfterComponent>(uid);
        var before = action.Comp.Cooldown;
        _actions.PerformAction(uid, action, ev);
        if (id == "ActionXenoBombard")
        {
            // The event is handled even on insufficient plasma. Only a real
            // channel starts a bombardment. Impact is observed separately.
            if (busy || !HasComp<ActiveDoAfterComponent>(uid)) return false;
            if (TryComp<CMUCasteCoordinationComponent>(uid, out var battery))
            {
                battery.Bombarding = true;
                battery.WindupWounds = WoundFraction(uid);
            }
            _steering.Unregister(uid);
            CountAbility(brain, id + "Started");
            return true;
        }
        // A zero-duration DoAfter (e.g. Boiler spray) starts its own native
        // cooldown on completion without setting Handled on the initial event.
        var cast = ev.Handled || ev is XenoSprayAcidActionEvent &&
            action.Comp.Cooldown is {} cooldown && cooldown != before;
        // Acid spray and other channels start a DoAfter before they report a use.
        // Preserve that channel and record a start separately from a confirmed cast.
        if (!cast && !busy && HasComp<ActiveDoAfterComponent>(uid))
        {
            if (id == "ActionXenoAcidBall" && TryComp<CMUCasteCoordinationComponent>(uid, out var caster))
            {
                caster.ChargingBall = target;
                caster.BallCall = null;
            }
            _steering.Unregister(uid);
            CountAbility(brain, id + "Started");
            return true;
        }
        if (cast)
        {
            CountAbility(brain, id);
            CallPartner(uid, target, id);
            if (id == "ActionXenoDeployTraps" && ev is WorldTargetActionEvent traps &&
                TryComp<CMUCasteCombatComponent>(uid, out var sapper))
                sapper.SnarePoint = traps.Target;
            if (target != uid && TryComp<CMUCasteCombatComponent>(uid, out var ranged) && ranged.FiringDistance > 0 &&
                ranged.Attacks.TryGetValue(id, out var range) && range > 3)
                ranged.FiringUntil = _time.CurTime + TimeSpan.FromSeconds(2.5);
        }
        return cast;
    }

    private static void CountAbility(CMURunnerCombatComponent brain, string id)
    {
        brain.AbilityUses[id] = brain.AbilityUses.GetValueOrDefault(id) + 1;
        brain.TraceAbility = id;
    }
}
