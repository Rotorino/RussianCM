using System.Linq;
using System.Numerics;
using Content.Server.CMU14.Xenomorphs.Lurker;
using Content.Shared._RMC14.Xenonids.Flurry;
using Content.Shared._RMC14.Tackle;
using Content.Shared._RMC14.Atmos;
using Content.Shared._RMC14.Xenonids.Crest;
using Content.Shared._RMC14.Xenonids.Heatshield;
using Content.Shared._RMC14.Xenonids.Energy;
using Content.Shared._RMC14.Xenonids.Hedgehog;
using Content.Shared._RMC14.Xenonids.Pheromones;
using Content.Shared.Stunnable;
using Content.Shared.CMU14.Threats.Mobs.Xeno.Caste.Bull;
using Content.Shared.CMU14.Threats.Mobs.Xeno.Caste.Warlock;
using Content.Shared.DoAfter;
using Robust.Shared.Maths;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private SharedXenoPheromonesSystem _pheromones = default!;
    [Dependency] private XenoEnergySystem _energy = default!;
    [Dependency] private SharedRMCFlammableSystem _flames = default!;

    private bool PrepareHeatshield(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        TimeSpan now, bool clear, bool aligned, bool screened, float gap, float fraction)
    {
        var braced = TryComp<XenoCrestComponent>(uid, out var crest) && crest.Lowered;
        if (braced && TryCasteAction(uid, brain, uid, "ActionXenoToggleCrest"))
            braced = false;
        if (_flames.IsOnFire((uid, null)))
        {
            // After ignition the starting plasma covers only one follow-up.
            // Spend it on faster claws in contact or use the spray at range.
            // The selected marine is guaranteed to be in the spray.
            // Aim through the lead, so a nearby partner can be caught
            // without risking the whole cast on a crossing target.
            if (clear && aligned && gap < 2.5f && brain.SupportingMarine != null &&
                _xform.GetMapCoordinates(uid).InRange(brain.SupportPosition, 3.5f))
                TryCasteAction(uid, brain, target, "ActionXenoVomitBile");
            if (clear && gap < 2.5f && !HasComp<XenoThermoregulatingComponent>(uid))
                TryCasteAction(uid, brain, uid, "ActionXenoThermoregulation");
            if (clear && gap <= 5 && TryCasteAction(uid, brain, target, "ActionXenoVomitBile"))
                brain.NextThink = now + _time.TickPeriod;
            return false;
        }

        // Ignition roots us for 1.5 seconds. Don't start in the open on
        // approach. In contact, a fresh tackle buys time to ignite and
        // still use the speed boost before the lead can stand again.
        var release = now + TimeSpan.FromSeconds(1.5);
        var safeToLight = brain.SupportingMarine is {} partner &&
                          (HeldThrough(partner, release) ||
                           CoverAt(brain.SupportPosition, _xform.GetMapCoordinates(uid)) == 3) &&
                          (!brain.IncomingByMarine.TryGetValue(partner, out var hits) ||
                           hits.Count == 0 || now - hits[^1].Time > TimeSpan.FromSeconds(0.45));
        // Once the other marine is actually down, the survivor's own
        // knockdown can cover the channel. Keep dealing damage in reach.
        var alone = brain.BrokePair && brain.DownedMarine != null && brain.SupportingMarine == null;
        var freshPin = clear && brain.SupportingMarine != null && fraction > 0.66f && gap <= 1.45f &&
                       brain.TackleTarget == target && brain.TackleUntil > release &&
                       HeldThrough(target, now + TimeSpan.FromSeconds(3.5));
        var held = clear && brain.TackleTarget == target &&
                   HeldThrough(target, now + TimeSpan.FromSeconds(3)) &&
                   _melee.TryGetWeapon(uid, out _, out var weapon) && weapon.NextAttack > now &&
                   (alone && fraction > 0.14f && gap <= _range.GetUserLightAttackRange(uid, target, weapon) ||
                    screened && gap <= 0.6f && fraction > 0.43f && safeToLight &&
                    _xform.GetMapCoordinates(uid).InRange(brain.SupportPosition, 5f));
        if (!freshPin && !held && (brain.BrokePair || fraction < 0.85f || gap < 5.5f ||
            clear && (gap < 8 || !safeToLight || brain.IncomingDps > 0)) ||
            ReadyAction(uid, "ActionXenoSelfImmolate") == null)
            return false;
        StartAttackManeuver(uid, brain, RunnerDecision.Preparing);
        if (!braced)
            TryCasteAction(uid, brain, uid, "ActionXenoToggleCrest");
        if (!TryCasteAction(uid, brain, uid, "ActionXenoSelfImmolate"))
            return false;
        brain.Exchange = ExchangeDecision.Continue;
        brain.PlanReason = freshPin || held ? "Ignite during the knockdown" : "Ignite before spraying bile";
        brain.NextThink = now + _time.TickPeriod * 2;
        return true;
    }

    // Taking hits and landing claws both build shards. Shedding early loses
    // the armor bonus and locks out further gain for the rest of the pass.
    private bool CanSpendShards(EntityUid uid, string action)
    {
        if (!TryComp<XenoEnergyComponent>(uid, out var energy) ||
            !TryComp<XenoSpikeShieldComponent>(uid, out var shield))
            return false;

        var reserve = ReadyAction(uid, "ActionXenoSpikeShield") != null;
        if (action == "ActionXenoSpikeShed")
            return !reserve && TryComp<XenoSpikeShedComponent>(uid, out var shed) &&
                   _energy.HasEnergy((uid, energy), shed.MinShards);

        return ReadyAction(uid, action) is {} shot && TryComp<XenoActionEnergyComponent>(shot.Owner, out var charge) &&
               _energy.HasEnergy((uid, energy), charge.Cost + (reserve ? shield.ShardCost : 0));
    }

    private bool PlanPsychicShield(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        CMUXenoWarlockComponent warlock, bool clear, Vector2 offset, TimeSpan now)
    {
        const string shield = "CMUActionXenoPsychicShield";
        if (warlock.PsychicShieldSegments.Count == 0)
        {
            if (!clear || offset.LengthSquared() < 2.25f || warlock.NextPsychicShieldAt > now ||
                HasComp<ActiveDoAfterComponent>(uid) || !TryCasteAction(uid, brain, target, shield))
                return false;
            StartAttackManeuver(uid, brain, RunnerDecision.Preparing);
            brain.PlanReason = "Raise psychic shield toward the pursuers";
        }
        else
        {
            var direction = warlock.PsychicShieldDirection;
            var facing = direction.ToVec();
            var ahead = -Vector2.Dot(facing, offset);
            var outflanked = clear && ahead < 0.65f;
            // Release while the lead marine is still in front of the shield face.
            // Once they cross the face a reflected shot will travel away from them.
            var across = MathF.Abs(Vector2.Dot(new Vector2(-facing.Y, facing.X), offset));
            var reflect = clear && warlock.FrozenProjectiles.Count >= 3 &&
                          (ahead < 2.4f || across < 0.42f && ahead < 3.6f);
            brain.PlanReason = $"Shield holding {warlock.FrozenProjectiles.Count} shots";
            if ((outflanked || reflect) && TryCasteAction(uid, brain, uid, shield))
                brain.PlanReason = "Release the shield before the marine passes it";
            // Start charging as the pair enters range. A charge started
            // after the lead turns is likely to land on an empty tile.
            else if (clear && !HasComp<ActiveDoAfterComponent>(uid) && ahead > 2 && ahead <= warlock.PsychicBlastRange &&
                     !warlock.PsychicBlastChanneling && !warlock.PsychicCrushChanneling &&
                     TryCasteAction(uid, brain, target, "CMUActionXenoPsychicBlast"))
                brain.PlanReason = "Channel psychic blast behind the shield";
        }
        brain.TookHit = false;
        brain.Exchange = ExchangeDecision.Continue;
        brain.NextThink = now + _time.TickPeriod * 2;
        return true;
    }

    private void CheckFrenzy(EntityUid uid, CMURunnerCombatComponent brain, TimeSpan now)
    {
        brain.NextFrenzy = now + TimeSpan.FromSeconds(2);
        if (!HasComp<XenoPheromonesComponent>(uid) || ReadyAction(uid, "ActionXenoPheromones") == null ||
            !_pheromones.TryStartFrenzy(uid))
            return;

        brain.StartedFrenzy = true;
        CountAbility(brain, "ActionXenoFrenzyPheromones");
    }

    private void CloseBehindLead(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        float reach, TimeSpan now, string reason)
    {
        if (brain.EscapePoint != null || brain.Decision != RunnerDecision.ClosingToStrike)
            StartAttackManeuver(uid, brain, RunnerDecision.ClosingToStrike);
        brain.PlanReason = reason;
        brain.Exchange = ExchangeDecision.Continue;
        brain.TookHit = false;
        brain.NextThink = now + _time.TickPeriod;
        Move(uid, new Robust.Shared.Map.EntityCoordinates(target, Vector2.Zero), reach * 0.7f, immediate: true);
    }

    private bool PressOpening(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, Vector2 velocity, Robust.Shared.Map.MapCoordinates threat, float gap, float reach,
        TimeSpan now, float fraction, bool opening, bool coated, bool tremor, float survival)
    {
        var toxic = kit.Opener?.Id == "ActionXenoToxicSpit";
        var sentinel = kit.Opener?.Id == "ActionXenoScatteredSpit";
        var inReach = gap <= reach;
        var approach = opening && gap <= 6.5f && fraction >= 0.6f && survival > 1.2f;
        if (sentinel)
        {
            // Neither spit deals damage. Use the narrow shot to slow the
            // approach, then the spread at contact to bridge the delay
            // before Paralyzing Slash takes effect.
            var held = HasComp<StunnedComponent>(target);
            if (!approach && gap > reach + 0.65f && !(held && gap < 4f && fraction > 0.6f) ||
                fraction < 0.35f && !opening && !inReach)
                return false;
            if (gap <= 2.5f)
                TryCasteAction(uid, brain, uid, "ActionXenoParalyzingSlash");
            if (!held && now >= kit.NextAbility &&
                (gap <= 2.5f && TryCasteAction(uid, brain, target, "ActionXenoScatteredSpit") ||
                 kit.Attacks.TryGetValue("ActionXenoSlowingSpit", out var range) && gap <= range &&
                 TryCasteAction(uid, brain, target, "ActionXenoSlowingSpit")))
                kit.NextAbility = now + TimeSpan.FromSeconds(0.35);
        }
        else if (toxic)
        {
            if (!approach && !(coated && gap <= reach + 0.6f) && !inReach)
                return false;
            // Spit adds the first five stacks. Three coated claws can then
            // trigger the armor surge. Don't run off during the spit cooldown.
            if (gap <= 1.5f && UsefulAttack(uid, target, "ActionXenoDrainSting") &&
                TryCasteAction(uid, brain, target, "ActionXenoDrainSting"))
            {
                kit.SequenceTarget = null;
                if (!_mob.IsAlive(target)) return true;
            }
            if (gap > 1.5f && !coated && ReadyAction(uid, "ActionXenoToxicSlash") == null)
                return false;
            if (now >= kit.NextAbility && TryCasteAction(uid, brain, target, "ActionXenoToxicSpit"))
                kit.NextAbility = now + TimeSpan.FromSeconds(0.35);
            if (!coated && !approach && fraction < 0.4f)
                return false;
        }
        else if (!tremor)
        {
            if (ReadyAction(uid, "ActionXenoTremor") == null || !approach && !inReach)
                return false;
            // Spend the two-second stun at contact, so both marines can be
            // caught and the first swipe doesn't cost any of the stun.
            if (inReach && !TryCasteAction(uid, brain, uid, "ActionXenoTremor"))
                return false;
        }
        if (!inReach)
        {
            if (!_steering.CanMoveStraightTo(uid, threat)) return false;
            CloseBehindLead(uid, brain, target, reach, now, sentinel ? "Close behind the slowing spit" :
                toxic ? "Follow the spit into coated claw range" : "Close to catch both marines in Tremor");
            return true;
        }
        if (brain.EscapePoint != null || brain.Decision != RunnerDecision.Pressing)
            StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
        brain.TookHit = false;
        brain.Exchange = ExchangeDecision.Continue;
        brain.NextThink = now + _time.TickPeriod;
        brain.PlanReason = sentinel ? "Deliver Paralyzing Slash" :
            toxic ? "Build toxin stacks with claws" : "Strike during Tremor";
        if (_melee.TryGetWeapon(uid, out var id, out var weapon) && weapon.NextAttack <= now)
            Slash(uid, brain, target, id, weapon);
        if (_mob.IsAlive(target))
            PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
        return true;
    }

    // The survivor can still fire through the fallen marine. Move across
    // its approach without leading it away from the damaging cloud.
    private bool StepInShroud(EntityUid uid, CMURunnerCombatComponent brain,
        Robust.Shared.Map.MapCoordinates here, Vector2 offset, TimeSpan now)
    {
        if (offset.LengthSquared() < 0.01f)
            return false;

        var side = Bearing(new Vector2(-offset.Y, offset.X));
        if (Vector2.Dot(side, _physics.GetMapLinearVelocity(uid)) > 0)
            side = -side;
        var grid = _xform.GetMoverCoordinates(uid).EntityId;
        for (var i = 0; i < 2; i++, side = -side)
        {
            var point = here.Offset(side * 0.8f - offset * 0.33f);
            if (!_lookup.GetEntitiesInRange(point, 0.65f).Any(e => MetaData(e).EntityPrototype?.ID == "RMCSmokeAcidShroud") ||
                !_steering.CanMoveStraightTo(uid, point))
                continue;

            brain.PlanReason = "Sidestep inside the acid cloud";
            Move(uid, _xform.ToCoordinates(grid, point), 0.1f, immediate: true);
            brain.NextThink = now + _time.TickPeriod * 5;
            return true;
        }
        return false;
    }

    private bool TryPressSpray(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, EntityUid partner, float gap, float reach, float speed, bool partnerOpen,
        bool canCross, TimeSpan now)
    {
        if (!HasComp<StunnedComponent>(target) || !_melee.TryGetWeapon(uid, out var weaponId, out var weapon))
            return false;

        var approach = TimeSpan.FromSeconds(MathF.Max(0, gap - reach) / speed);
        var arrival = now + approach;
        if (!HeldThrough(target, arrival))
            return false;

        // A healthy Boiler can cross to the stunned marine even if the
        // partner dodges the spray. Check its lane again before channeling.
        if ((partnerOpen || gap > reach + 0.5f) && !HeldThrough(partner, arrival))
        {
            var channel = now + TimeSpan.FromSeconds(MathF.Max(0, gap - 0.8f) / speed + 1);
            if (!canCross || kit.Opener?.Id != "ActionXenoBombard" ||
                !HeldThrough(target, channel) || ReadyAction(uid, "ActionXenoAcidShroud") == null)
                return false;
        }

        var there = _xform.GetMapCoordinates(target);
        if (gap > reach && !_steering.CanMoveStraightTo(uid, there))
            return false;

        if (brain.EscapePoint != null || brain.Decision != RunnerDecision.Pressing)
            StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
        kit.PeekPoint = kit.ReloadCover = null;
        brain.Exchange = ExchangeDecision.Continue;
        brain.PlanReason = "Close while the acid spray holds the lead marine";
        brain.TookHit = false;
        brain.NextThink = now + _time.TickPeriod * 2;
        if (gap <= 2.3f)
        {
            TryMobileCast(uid, brain, kit, target, gap, now);
            if (gap <= reach && weapon.NextAttack <= now && _mob.IsAlive(target))
                Slash(uid, brain, target, weaponId, weapon);
            if (!_mob.IsAlive(target))
                return true;
            brain.ClosePassUntil = now + TimeSpan.FromSeconds(0.85);
            // Use the melee recovery for the shroud's stationary channel.
            // Waiting for the stun to wear off lets the marine walk out.
            var release = now + TimeSpan.FromSeconds(1);
            if (kit.Opener?.Id == "ActionXenoBombard" && gap < 0.9f &&
                weapon.NextAttack > now && HeldThrough(target, release) &&
                (canCross || HeldThrough(partner, release) ||
                 CoverAt(brain.SupportPosition, _xform.GetMapCoordinates(uid)) == 3) &&
                TryCasteAction(uid, brain, uid, "ActionXenoAcidShroud"))
            {
                StartAttackManeuver(uid, brain, RunnerDecision.UsingCasteAbility);
                brain.PlanReason = "Shroud the stunned marine while the claws recover";
                return true;
            }
        }

        // Shroud is centered on the Boiler. While the spray pins the
        // lead, close the remaining distance instead of stepping sideways
        // out of range of the second marine. Recheck both stuns on arrival.
        if (kit.Opener?.Id == "ActionXenoBombard" && gap > 0.55f &&
            HeldThrough(target, now + TimeSpan.FromSeconds(1 + (gap - 0.55f) / speed)) &&
            ReadyAction(uid, "ActionXenoAcidShroud") != null && _steering.CanMoveStraightTo(uid, there))
        {
            brain.NextThink = now + _time.TickPeriod;
            Move(uid, new Robust.Shared.Map.EntityCoordinates(target, Vector2.Zero), 0.25f, immediate: true);
            return true;
        }
        PositionForContact(uid, brain, target, _physics.GetMapLinearVelocity(target), reach, 0, now, partnerOpen);
        return true;
    }

    private bool HeldThrough(EntityUid marine, TimeSpan until) =>
        HasComp<StunnedComponent>(marine) &&
        _effects.TryGetTime(marine, SharedStunSystem.ParalyzeId, out var stun) &&
        stun.EndEffectTime is {} end && end > until;

    private bool TryVampireFollowUp(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        float gap, float reach) =>
        gap <= 2.5f && (TryComp<XenoFlurryComponent>(uid, out var flurry) && gap <= flurry.Range &&
                        TryCasteAction(uid, brain, target, "ActionXenoFlurry") ||
                        gap > reach && TryCasteAction(uid, brain, target, "ActionXenoTailJab"));

    // Never shelter behind a fallen marine. The partner can fire through
    // it, so spend a ready attack now and move before the next exchange.
    private bool CounterSurvivor(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        Vector2 velocity, float gap, float reach, TimeSpan now, float enemy, float hit, float fraction,
        CMUCasteCombatComponent? kit, float speed, float approachSpeed)
    {
        if (!_melee.TryGetWeapon(uid, out var id, out var weapon))
            return false;

        // A wounded caste can still interrupt a healthy pursuer. Compare
        // travel and remaining disarms with the time left under fire before
        // spending the cooldown on a parting swipe.
        var heatshield = HasComp<XenoHeatshieldComponent>(uid);
        TryComp<CMULurkerCombatComponent>(uid, out var lurker);
        var canCounter = heatshield || lurker is { Vampire: false } ||
                         kit?.Preparation?.Id is "ActionXenoProduceChemical" or "ActionXenoStoreAcid";
        if ((kit?.Stance == CasteStance.DefendWeeds || canCounter) && brain.DownedMarine != null &&
            fraction > 0.17f && (fraction < 0.55f || canCounter) && enemy > hit * 3 && !HasComp<StunnedComponent>(target) &&
            TryComp<TackleComponent>(uid, out var tackle) && tackle.Min <= 2)
        {
            var range = _range.RMCGetUserDisarmRange(uid, target, weapon);
            var attempts = TackleProgress(uid, target, now);
            var swing = MathF.Max(0, (float)(weapon.NextAttack - now).TotalSeconds);
            var first = MathF.Max(swing, MathF.Max(0, gap - range) / approachSpeed);
            var rate = MathF.Max(0.1f, _melee.GetAttackRate(id, uid, weapon));
            var interrupt = first + Math.Max(0, tackle.Min - attempts - 1) / rate;
            var inTime = brain.IncomingDps <= 0 || interrupt + 0.1f < brain.SurvivalSeconds;
            if (inTime && gap <= range + 0.4f &&
                TryIsolate(uid, brain, target, velocity, gap, reach, now, enemy, hit, fraction, false))
            {
                brain.Disengaging = false;
                return true;
            }

            var threat = _xform.GetMapCoordinates(target);
            if (inTime && gap > range + 0.4f && gap <= range + 2 && first < 1.1f &&
                (approachSpeed > speed + 0.6f || !brain.Disengaging || attempts > 0) &&
                _steering.CanMoveStraightTo(uid, threat))
            {
                if (brain.Decision != RunnerDecision.ClosingToStrike || brain.EscapePoint != null)
                {
                    StartAttackManeuver(uid, brain, RunnerDecision.ClosingToStrike);
                    brain.CombatPosition = null;
                }
                brain.Disengaging = false;
                brain.TookHit = false;
                brain.Exchange = ExchangeDecision.Continue;
                brain.PlanReason = "Meet the survivor for a disarm before it can keep firing";
                brain.NextThink = now + _time.TickPeriod;
                if (!CrossPursuit(uid, brain, threat, velocity, range, swing, speed, now))
                    Move(uid, _xform.GetMoverCoordinates(target), range * 0.7f, immediate: true);
                return true;
            }
        }

        if (lurker?.Vampire == true && TryVampireFollowUp(uid, brain, target, gap, reach))
        {
            brain.Exchange = ExchangeDecision.Continue;
            brain.PlanReason = "Counter the survivor with the Rush follow-up";
            brain.NextThink = now + _time.TickPeriod;
            return true;
        }

        if (kit?.Opener?.Id == "ActionXenoTailSeize" && gap is > 2.3f and <= 4 &&
            velocity.LengthSquared() < 0.36f && now >= kit.NextAbility && fraction > 0.45f &&
            (brain.IncomingDps == 0 || brain.SurvivalSeconds > 1.5f) &&
            TryCasteAction(uid, brain, target, "ActionXenoAbduct"))
        {
            StartAttackManeuver(uid, brain, RunnerDecision.UsingCasteAbility);
            brain.PlanReason = "Pull the survivor back within reach";
            brain.Exchange = ExchangeDecision.Continue;
            kit.NextAbility = now + TimeSpan.FromSeconds(0.8);
            return true;
        }

        if (kit?.Preparation?.Id == "ActionXenoProduceChemical" && gap <= 2.3f &&
            TryMobileCast(uid, brain, kit, target, gap, now) && !_mob.IsAlive(target))
            return true;

        if (gap > reach || weapon.NextAttack > now || brain.TackleTarget != null ||
            brain.Disengaging && enemy > hit || enemy > hit * 2 && fraction > 0.52f)
            return false;

        brain.Exchange = enemy <= hit * 2 ? ExchangeDecision.Finish : ExchangeDecision.Continue;
        brain.Decision = RunnerDecision.Pressing;
        brain.PlanReason = "Strike the survivor before moving off the line";
        brain.NextThink = now + _time.TickPeriod;
        brain.TookHit = false;
        Slash(uid, brain, target, id, weapon);
        if (_mob.IsAlive(target))
            PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
        return true;
    }

    private int TackleProgress(EntityUid uid, EntityUid target, TimeSpan now)
    {
        if (!TryComp<TackledRecentlyComponent>(uid, out var recent)) return 0;
        var trackers = recent.Trackers;
        return trackers.TryGetValue(target, out var progress) &&
               now - progress.Last < recent.ExpireAfter ? progress.Count : 0;
    }

    // Builders lack a damaging opener. Spend claw cooldowns on a tackle only while
    // the marine still has enough health to make a prolonged exchange necessary.
    private bool TryIsolate(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target, Vector2 velocity,
        float gap, float reach, TimeSpan now, float enemy, float hit, float fraction, bool crossfire,
        TimeSpan? pinnedUntil = null, bool finishPin = false)
    {
        if (!TryComp<TackleComponent>(uid, out var tackle) || !HasComp<TackleableComponent>(target) ||
            !_melee.TryGetWeapon(uid, out var weaponId, out var weapon))
            return false;

        var stunned = pinnedUntil == null && HasComp<StunnedComponent>(target);
        var continuing = brain.TackleTarget == target;
        // A long disarm sequence can leave a light caste too hurt to
        // survive the marine standing up. Use the back of the stun for
        // the next tackle only when a finish would take longer. Always
        // spend the first part of each knockdown on damage.
        var guardLast = brain.BrokePair && brain.DownedMarine != null &&
            HasComp<XenoHeatshieldComponent>(uid) && brain.LastClaw is {} strike && strike.Target == target;
        if (continuing && stunned && !crossfire && (brain.SupportingMarine != null || guardLast) &&
            fraction < 0.65f && enemy > hit * 2 && weapon.NextAttack <= now &&
            (HasComp<XenoHeatshieldComponent>(uid) ||
             TryComp<CMUCasteCombatComponent>(uid, out var form) && FollowThroughTackle(form)) &&
            _effects.TryGetTime(target, SharedStunSystem.ParalyzeId, out var effect) &&
            effect.EndEffectTime is {} end && end > now)
        {
            var rate = MathF.Max(0.1f, _melee.GetAttackRate(weaponId, uid, weapon));
            var swings = (end - now).TotalSeconds * rate;
            // Against the last marine a Heatshield can spend the early
            // part of the pin on claws. Start renewing with just enough
            // swings for the earliest knockdown, including this swing.
            var budget = guardLast ? tackle.Min - 0.75 :
                Math.Min(tackle.Max, tackle.StunMin.TotalSeconds * 2 * rate - 1.05);
            if (swings <= budget && enemy > hit * (Math.Ceiling(swings) + (fraction > 0.4f && !guardLast ? 1 : 0)) &&
                gap <= _range.RMCGetUserDisarmRange(uid, target, weapon))
            {
                pinnedUntil = end;
                stunned = false;
            }
        }
        // After a knockdown, compare the remaining swipes with the best
        // possible disarm. Don't pay for a fresh tackle to land two hits.
        if (continuing && !stunned && (enemy <= hit ||
            enemy <= hit * 2 && tackle.Min - TackleProgress(uid, target, now) >= 2))
        {
            brain.TackleTarget = null;
            if (gap > reach + 0.35f)
                return false;
            brain.Exchange = ExchangeDecision.Finish;
            brain.Decision = RunnerDecision.Pressing;
            brain.PlanReason = "Finish the recovering marine before restarting a tackle";
            brain.TookHit = false;
            brain.NextThink = now + _time.TickPeriod;
            if (gap <= reach && weapon.NextAttack <= now)
                Slash(uid, brain, target, weaponId, weapon);
            if (_mob.IsAlive(target))
                PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
            return true;
        }
        var range = _range.RMCGetUserDisarmRange(uid, target, weapon);
        var approach = brain.BrokePair && fraction > 0.5f ? 2.5f : 0.4f;
        // Disarming can need several consecutive attacks. If the other
        // marine has a clear shot, compare the earliest possible stun
        // with the time left under fire, including attempts already made.
        if (!stunned && pinnedUntil == null && crossfire && brain.IncomingHits.Count >= 2 && brain.SurvivalSeconds > 0)
        {
            var attempts = TackleProgress(uid, target, now);
            var delay = Math.Max(0, (weapon.NextAttack - now).TotalSeconds);
            var interval = 1 / MathF.Max(0.1f, _melee.GetAttackRate(weaponId, uid, weapon));
            var earliest = delay + Math.Max(0, tackle.Min - attempts - 1) * interval;
            if (earliest + 0.25f >= brain.SurvivalSeconds)
            {
                brain.TackleTarget = null;
                return false;
            }
        }
        if (!stunned && !continuing &&
            (gap > range + approach || enemy <= hit * 3 ||
             fraction < (crossfire ? 0.45f : 0.15f)))
            return false;

        if (!continuing)
        {
            StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
            brain.TackleTarget = target;
            brain.TackleUntil = now + TimeSpan.FromSeconds(3);
            brain.CombatPosition = null;
            brain.FightingCorner = null;
        }
        brain.TookHit = false;
        brain.Exchange = ExchangeDecision.Continue;
        brain.PlanReason = stunned ? "Strike during the knockdown" : "Tackle the pursuer";
        if (stunned)
            brain.TackleUntil = now + TimeSpan.FromSeconds(0.35);
        // The ranged kit has its own cooldown. Don't lose a recovered
        // spit or the strain's special tail strike during a tackle.
        TryComp<CMUCasteCombatComponent>(uid, out var kit);
        if ((stunned || weapon.NextAttack > now) && kit != null &&
            kit.FiringDistance > 0 && kit.Opener?.Id != "CMUActionXenoPsychicCrush" &&
            TryMobileCast(uid, brain, kit, target, gap, now) && !_mob.IsAlive(target))
            return true;
        if (weapon.NextAttack <= now)
        {
            if (stunned && gap <= 2.3f)
            {
                var tail = HasComp<XenoHeatshieldComponent>(uid) ? "ActionXenoTailSlam" : "ActionXenoTailStab";
                if (!TryCasteAction(uid, brain, target, tail) && gap <= reach)
                    Slash(uid, brain, target, weaponId, weapon);
            }
            else if (!stunned && gap <= range)
            {
                _combat.SetInCombatMode(uid, true);
                if (!_melee.AttemptDisarmAttack(uid, weaponId, weapon, target))
                {
                    brain.TackleTarget = null;
                    return false;
                }
                CountAbility(brain, "ActionXenoTackleAttempt");
                brain.TackleUntil = now + TimeSpan.FromSeconds(2);
                if (pinnedUntil is {} pinEnd
                    ? HeldThrough(target, pinEnd + TimeSpan.FromSeconds(0.15))
                    : HasComp<StunnedComponent>(target))
                {
                    CountAbility(brain, "ActionXenoKnockdown");
                    CallPartner(uid, target, "ActionXenoKnockdown");
                    stunned = true;
                }
            }
        }

        if (weapon.NextAttack > now && weapon.NextAttack < brain.NextThink)
            brain.NextThink = weapon.NextAttack;
        if (!_mob.IsAlive(target))
            return true;
        // The partner can still shoot during the lead's knockdown.
        // Keep dodging until both are disabled or terrain breaks the lane.
        // Recheck ignition as soon as a claw goes on cooldown, before
        // movement or the end of a stun closes the channel window.
        if (stunned && !crossfire && HasComp<XenoHeatshieldComponent>(uid) &&
            (brain.SupportingMarine != null && gap <= 0.6f ||
             brain.BrokePair && brain.DownedMarine != null && fraction > 0.14f && gap <= reach) &&
            !_flames.IsOnFire((uid, null)) && HeldThrough(target, now + TimeSpan.FromSeconds(3)))
        {
            brain.NextThink = now + _time.TickPeriod;
            _steering.Unregister(uid);
            return true;
        }
        if ((finishPin || kit?.Stance == CasteStance.Skirmish ||
            kit?.Opener?.Id == "ActionXenoVomitBile") && !stunned)
            brain.NextThink = now + _time.TickPeriod;
        // Give the Sapper room to step sideways on cooldown. The
        // disarm above still checks its own range before each attempt.
        var strikeRange = stunned || kit?.Opener?.Id == "ActionXenoDeployTraps" ? reach : range;
        PositionForContact(uid, brain, target, velocity, strikeRange, 0, now, !stunned || crossfire);
        return true;
    }

    // Follow through long disarm sequences. Leave room for the other
    // strains to fire or complete an opener on their own cooldown.
    private static bool FollowThroughTackle(CMUCasteCombatComponent? kit) =>
        kit is { Stance: CasteStance.DefendWeeds, Opener: null } &&
        kit.Preparation?.Id is null or "ActionXenoPlantWeedsHardy" or "ActionXenoPlantWeeds" ||
        kit is { Stance: CasteStance.Skirmish, PressMelee: false } &&
        kit.Preparation?.Id is null or "ActionXenoProduceChemical" or "CMUActionXenoGamble";

}
