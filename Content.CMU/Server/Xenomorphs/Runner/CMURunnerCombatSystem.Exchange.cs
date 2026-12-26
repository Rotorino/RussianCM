using System.Linq;
using System.Numerics;
using Content.Server.CMU14.Xenomorphs.Lurker;
using Content.Shared.CMU14.Threats.Mobs.Xeno.Caste.Warlock;
using Content.Shared.DoAfter;
using Content.Shared.Mobs;
using Content.Shared.Stunnable;
using Content.Shared.Movement.Components;
using Content.Shared._RMC14.Tackle;
using Content.Shared._RMC14.Xenonids.Construction.DeployedTraps;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Energy;
using Content.Shared._RMC14.Xenonids.Heatshield;
using Content.Shared._RMC14.Xenonids.Projectile.Spit.Charge;
using Content.Shared._RMC14.Xenonids.Spray;
using Content.Shared._RMC14.Xenonids.Stab;
using Content.Shared._RMC14.Xenonids.Hedgehog;
using Content.Shared._RMC14.Xenonids.Reaper;
using Content.Shared._RMC14.Xenonids.Sentinel;
using Content.Shared._RMC14.Xenonids.Despoiler;
using Robust.Shared.Map;
using Robust.Shared.Maths;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private Content.Shared.StatusEffectNew.StatusEffectsSystem _effects = default!;

    private static readonly TimeSpan DamageWindow = TimeSpan.FromSeconds(3);

    private static void RecordDamage(List<(TimeSpan Time, float Damage)> hits, TimeSpan now, float damage)
    {
        if (damage <= 0) return;
        hits.RemoveAll(hit => now - hit.Time > DamageWindow);
        // Pellets and simultaneous damage types are a single observation of an attack.
        if (hits.Count > 0 && hits[^1].Time == now)
            hits[^1] = (now, hits[^1].Damage + damage);
        else
            hits.Add((now, damage));
    }

    private static float RecentRate(List<(TimeSpan Time, float Damage)> hits, TimeSpan now)
    {
        if (hits.Count == 0) return 0;
        hits.RemoveAll(hit => now - hit.Time > DamageWindow);
        if (hits.Count == 0) return 0;
        var duration = (float) (now - hits[0].Time).TotalSeconds;
        var interval = hits.Count > 1 ? (float) (hits[^1].Time - hits[0].Time).TotalSeconds / (hits.Count - 1) : 1;
        var total = 0f;
        foreach (var hit in hits) total += hit.Damage;
        return total / MathF.Max(0.8f, duration + Math.Clamp(interval, 0.25f, 1f));
    }

    // React to a new burst without assuming every marine can keep landing hits. A long
    // retreat before the burst must not dilute it, and an old burst must not veto a new pass.
    private static float IncomingRate(List<(TimeSpan Time, float Damage)> hits, TimeSpan now)
    {
        var rate = RecentRate(hits, now);
        if (hits.Count == 0) return 0;
        var sinceHit = (float)(now - hits[^1].Time).TotalSeconds;
        var recent = 0f;
        var samples = 0;
        for (var i = hits.Count - 1; i >= 0 && (now - hits[i].Time).TotalSeconds <= 0.8; i--)
        {
            recent += hits[i].Damage;
            samples++;
        }
        if (samples > 1) rate = MathF.Max(rate, recent / 0.8f);
        return rate * Math.Clamp(1.6f - sinceHit, 0.25f, 1);
    }

    // Score the two contacts from the same observation. Preserve focus on a wounded marine
    // unless its partner is substantially easier to reach or has cut off the current route.
    private bool PreferContact(EntityUid uid, EntityUid target,
        EntityUid other, MapCoordinates here)
    {
        if (!_mob.IsAlive(other) || !_interaction.InRangeUnobstructed(uid, other, 10) ||
            HasComp<XenoLeapingComponent>(uid) || HasComp<ActiveDoAfterComponent>(uid))
            return false;
        if (!_mob.IsAlive(target) || !_interaction.InRangeUnobstructed(uid, target, 12))
            return true;
        var first = _xform.GetWorldPosition(target);
        var second = _xform.GetWorldPosition(other);
        float Value(EntityUid marine, Vector2 point)
        {
            var injury = _thresholds.TryGetThresholdForState(marine, MobState.Critical, out var limit)
                ? _damage.GetTotalDamage(marine).Float() / MathF.Max(1, limit.Value.Float()) : 0;
            var gap = Vector2.Distance(here.Position, point);
            // Avoid splitting a pass across two healthy targets after one is already wounded.
            return injury * (injury > 0.55f ? 8f : 5f) - gap + (gap <= 1.6f ? 1.5f : 0);
        }
        return Value(other, second) > Value(target, first) + 0.85f;
    }

    private bool PlanContact(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target, Vector2 offset,
        Vector2 velocity, bool clear, bool observed, TimeSpan now)
    {
        var pair = brain.SupportingMarine != null;
        var previous = brain.Exchange;
        brain.IncomingDps = IncomingRate(brain.IncomingHits, now);
        brain.SurvivalSeconds = brain.FinishSeconds = 0;
        brain.Exchange = ExchangeDecision.Assessing;
        brain.PlanReason = "";
        if (brain.Ambush == null && !pair && !brain.BrokePair && !brain.UnderPressure && (brain.IncomingDps == 0 ||
            brain.IncomingHits.Count == 1 && !HasComp<CMUCasteCombatComponent>(uid)))
            return false;
        if (!_thresholds.TryGetIncapThreshold(uid, out var limit) ||
            !_thresholds.TryGetThresholdForState(target, MobState.Critical, out var enemyLimit) ||
            !_melee.TryGetWeapon(uid, out var weaponId, out var weapon))
            return false;

        var health = limit.Value.Float();
        var remaining = MathF.Max(0, health - _damage.GetTotalDamage(uid).Float());
        var enemy = MathF.Max(0, enemyLimit.Value.Float() - _damage.GetTotalDamage(target).Float());
        var fraction = remaining / MathF.Max(1, health);
        var gap = offset.Length();
        var reach = _range.GetUserLightAttackRange(uid, target, weapon);
        var speed = MathF.Max(0.5f, Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed);
        var approachSpeed = MathF.Max(0.5f, speed + Vector2.Dot(velocity, Bearing(offset)));
        var swing = MathF.Max(0, (float)(weapon.NextAttack - now).TotalSeconds);
        var clawTime = MathF.Max(swing, MathF.Max(0, gap - reach) / approachSpeed);
        // Estimate follow-up damage from a recent claw against this marine.
        // A tail or acid splash is not repeatable on every swing, and a
        // single enhanced claw should not price the entire next exchange.
        var baseHit = weapon.Damage.GetTotal().Float();
        var hit = MathF.Max(1, baseHit * 0.7f);
        if ((pair || brain.BrokePair) && brain.LastClaw is {} claw && claw.Target == target &&
            now - claw.Time <= DamageWindow && claw.Damage > 0)
            hit = MathF.Max(1, MathF.Min(claw.Damage, baseHit * 1.25f));
        var measured = brain.OutgoingHits.TryGetValue(target, out var hits) ? RecentRate(hits, now) : 0;
        var meleeDps = hit * MathF.Max(0.1f, _melee.GetAttackRate(weaponId, uid, weapon));
        var finish = clawTime + MathF.Max(0, enemy - hit) / MathF.Max(meleeDps, measured);
        var contact = clawTime;
        TryComp<CMUCasteCombatComponent>(uid, out var kit);
        // A missed follow-up must not veto close control on subsequent passes.
        if (kit?.SequenceTarget is {} queued && (queued != target || now >= kit.SequenceUntil))
            kit.SequenceTarget = null;
        var ranged = kit is { FiringDistance: > 0 };
        if (pair && now >= brain.NextFrenzy)
            CheckFrenzy(uid, brain, now);
        var availableRange = 0f;
        if (kit != null && now >= kit.NextAbility && clear)
        {
            foreach (var (action, range) in kit.Attacks)
            {
                if (range <= availableRange || !UsefulAttack(uid, target, action) || ReadyAction(uid, action) == null)
                    continue;
                availableRange = range;
            }
            contact = MathF.Min(contact, MathF.Max(0, gap - availableRange) / approachSpeed);
            if (ranged && availableRange >= gap && measured > 0)
                finish = MathF.Min(finish, enemy / measured);
        }
        var praetorian = kit?.Opener?.Id == "ActionXenoAcidBall";
        var sapper = kit?.Opener?.Id == "ActionXenoDeployTraps";
        var saveDash = praetorian && (brain.BrokePair || pair && fraction < 0.9f);
        var canLeap = !saveDash && gap > reach && clear && TryComp<XenoLeapComponent>(uid, out var leap) &&
            gap <= (float)leap.Range && ReadyLeap(uid) != null && HasPounceLane(uid, target);
        if (canLeap)
        {
            contact = MathF.Min(contact, 0.25f);
            finish -= MathF.Max(0, clawTime - MathF.Max(0.25f, swing));
        }
        var survival = brain.IncomingDps > 0 ? remaining / brain.IncomingDps : float.PositiveInfinity;
        brain.SurvivalSeconds = float.IsFinite(survival) ? survival : 0;
        brain.FinishSeconds = MathF.Max(0.1f, finish);
        brain.UnderPressure = true;

        if ((pair || brain.BrokePair) && TryComp<CMUXenoWarlockComponent>(uid, out var warlock) &&
            PlanPsychicShield(uid, brain, target, warlock, clear, offset, now))
            return true;

        // Do not interrupt a native channel, a committed leap or a charged release with another order.
        if (HasComp<XenoLeapingComponent>(uid) || HasComp<ActiveDoAfterComponent>(uid))
        {
            // Self-immolation breaks on movement. A stationary claw
            // between the disarm and the spray is still a legal action.
            if (brain.Decision == RunnerDecision.Preparing && brain.TackleTarget == target &&
                clear && gap <= reach && swing <= 0 && HasComp<XenoHeatshieldComponent>(uid) &&
                HasComp<StunnedComponent>(target))
                Slash(uid, brain, target, weaponId, weapon);
            brain.Exchange = previous;
            return true;
        }
        if (HasComp<XenoDespoilerChargingBarrageComponent>(uid)) return false;
        // Plant under the actual engagement, not on a distant approach
        // tile. Planting is instant and leaves both the steering order
        // and the current claw or tackle available this tick.
        if (pair && clear && gap <= 1.65f &&
            kit is { Stance: CasteStance.DefendWeeds, Opener: null, Preparation: {} plant } &&
            now >= kit.NextPreparation && !_weeds.IsOnWeeds(uid))
        {
            kit.NextPreparation = now + TimeSpan.FromSeconds(1);
            if (TryCasteAction(uid, brain, uid, plant))
            {
                kit.WeedAnchor = _xform.GetMoverCoordinates(uid);
                kit.NextPreparation = now + TimeSpan.FromSeconds(8);
            }
        }
        var resinWalker = kit?.HomeAction?.Id == "ActionXenoResinWalker";
        if (resinWalker && (pair || brain.BrokePair) && now >= kit!.NextHomeAction)
        {
            var moving = gap > reach || velocity.LengthSquared() > 0.36f || brain.Disengaging ||
                         pair && brain.CombatPosition != null;
            UpdateResinWalker(uid, brain, kit, moving && _weeds.IsOnWeeds(uid), now);
        }
        if ((pair || brain.BrokePair) && kit?.Opener?.Id == "ActionXenoDeployTraps")
        {
            ExploitTrap(uid, brain, kit, target, clear, now, velocity);
            if (brain.BrokePair && clear && gap <= 7 && !HasComp<XenoCaughtInTrapComponent>(target))
                MinePursuit(uid, brain, target, velocity, gap);
        }
        // The Hedgehog is a contact fighter while building its shield.
        // Let the native hit reactions fire from close range. A shield is
        // instantaneous and doesn't have to wait for a claw or spit cooldown.
        var hedgehog = (pair || brain.BrokePair) && kit?.Preparation?.Id == "ActionXenoSpikeShield";
        if (hedgehog)
        {
            ranged = false;
            if (clear && (gap < 3 || brain.IncomingDps > 0) &&
                TryComp<XenoSpikeShieldComponent>(uid, out var spikes) &&
                TryComp<XenoEnergyComponent>(uid, out var shards) &&
                _energy.HasEnergy((uid, shards), spikes.ShardCost) &&
                TryCasteAction(uid, brain, uid, "ActionXenoSpikeShield"))
            {
                kit!.NextPreparation = now + spikes.Cooldown;
                brain.NextThink = now + _time.TickPeriod;
            }
        }
        // Check that the lead actually went down before relying on Tremor.
        var tremorWindow = clear && pair && kit?.Opener?.Id == "ActionXenoTremor" &&
                           HasComp<StunnedComponent>(target);

        var here = _xform.GetMapCoordinates(uid);
        var threat = observed ? _xform.GetMapCoordinates(target) :
            brain.LastSeen is {} seen ? _xform.ToMapCoordinates(seen) : here;
        // Toxic Slash is a four-second speed boost and a coating for the next
        // three claw hits. Activate on approach, before the first melee hit.
        var toxicPass = false;
        if ((pair || brain.BrokePair) && clear && kit?.Attacks.ContainsKey("ActionXenoToxicSlash") == true)
        {
            toxicPass = HasComp<XenoActiveToxicSlashComponent>(uid);
            if (!toxicPass && clawTime <= 0.85f && gap <= 4 && now >= kit.NextAbility &&
                TryCasteAction(uid, brain, uid, "ActionXenoToxicSlash"))
            {
                toxicPass = true;
                kit.FiringUntil = default;
                kit.ReloadCover = kit.PeekPoint = null;
                brain.CombatPosition = null;
                brain.NextPositionReview = default;
                brain.NextThink = now + _time.TickPeriod;
            }
            if (toxicPass) ranged = false;
        }
        // Alignment can put both marines in an area attack. It never stops their shots.
        var aligned = pair && InterceptsLane(brain.SupportPosition.Position, here.Position, threat.Position);
        var screened = brain.SupportingMarine is {} support &&
                       (CoverAt(brain.SupportPosition, here) == 3 || HeldThrough(support, now + TimeSpan.FromSeconds(0.4)));
        var supportOpen = pair && !screened;
        var crossfire = supportOpen && !HasComp<StunnedComponent>(target) && CoverAt(threat, here) < 3;
        // While waiting for the next swing, face the marine still firing.
        // The Bull's frontal armor only applies in the direction it faces.
        if (kit?.Attacks.ContainsKey("CMUActionXenoBullGore") == true && gap <= reach &&
            (clear || supportOpen))
        {
            var facing = supportOpen && HasComp<StunnedComponent>(target)
                ? brain.SupportPosition.Position - here.Position : -offset;
            if (facing.LengthSquared() > 0.001f)
                _xform.SetWorldRotation(uid, Angle.FromWorldVec(facing));
        }
        // Chase a short opening while both marines are in line or one cannot fire.
        if (pair && clear && kit?.Opener?.Id is ("ActionXenoToxicSpit" or "ActionXenoScatteredSpit" or "ActionXenoTremor") &&
            !(enemy <= hit && gap <= reach && swing <= 0) &&
            PressOpening(uid, brain, kit, target, velocity, threat, gap, reach, now, fraction,
                screened || aligned, toxicPass, tremorWindow, survival))
            return true;
        if (pair && clear && kit?.FollowUp?.Id == "ActionXenoVenatorAcidBlob" &&
            TryVenatorPass(uid, brain, kit, target, threat, velocity, gap, reach, now,
                fraction, enemy, crossfire, screened || aligned, weaponId, weapon))
            return true;
        // Spray can knock down both pursuers. The windup and a missed
        // spray give us no protection, so check the actual recovery times.
        var acidCaster = kit?.FollowUp?.Id is "ActionXenoSprayAcid" or "ActionXenoSprayAcidBoiler";
        // The cloud only reaches one tile beyond the release point. Stay
        // inside its footprint to draw a nearby pursuer into the next pulse.
        // Leave as soon as it stops closing or the actual gas dissipates.
        if (kit is { Opener.Id: "ActionXenoBombard" } && clear && (pair || brain.BrokePair) &&
            gap < 3.5f && (gap <= reach || Vector2.Dot(velocity, Bearing(offset)) > 0.6f) &&
            brain.AbilityUses.ContainsKey("ActionXenoAcidShroud") &&
            _lookup.GetEntitiesInRange(here, 0.7f).Any(e => MetaData(e).EntityPrototype?.ID == "RMCSmokeAcidShroud"))
        {
            brain.PlanReason = "Keep the pursuer inside the acid cloud";
            brain.Exchange = ExchangeDecision.Continue;
            brain.Decision = RunnerDecision.Pressing;
            brain.NextThink = now + _time.TickPeriod;
            brain.TookHit = false;
            // Once the lead falls the second marine can keep firing into
            // the cloud. Cross its approach while the next pulse builds.
            if (brain.BrokePair && gap <= reach + 1.5f &&
                CrossPursuit(uid, brain, threat, velocity, reach, swing, speed, now, HasComp<StunnedComponent>(target)))
                brain.PlanReason = "Cross the pursuit through the acid cloud";
            else if (!brain.BrokePair || gap > reach || !StepInShroud(uid, brain, here, offset, now))
                _steering.Unregister(uid);
            if (gap <= reach && weapon.NextAttack <= now)
                Slash(uid, brain, target, weaponId, weapon);
            else if (gap <= 2.3f)
                TryMobileCast(uid, brain, kit, target, gap, now);
            return true;
        }
        if (acidCaster && clear && brain.SupportingMarine is {} second)
        {
            if (TryPressSpray(uid, brain, kit!, target, second, gap, reach, speed, supportOpen,
                    fraction > 0.7f && survival > 1.8f, now))
                return true;

            // Acid travels tile by tile. If both pursuers are still in
            // the line, follow the wave before they separate.
            // Break off on a sidestep or when the spray ends without a hit.
            if (aligned && fraction > 0.6f && gap > reach && survival > 1.25f &&
                HasComp<ActiveAcidSprayingComponent>(uid) && _steering.CanMoveStraightTo(uid, threat))
            {
                CloseBehindLead(uid, brain, target, reach, now, "Follow the spray while the marines are in line");
                return true;
            }
        }
        var afterSpray = acidCaster && pair && clear && now < brain.ClosePassUntil &&
                         gap <= reach + 0.5f && enemy <= enemyLimit.Value.Float() * 0.7f;
        // Boiler can shroud the bend as the lead rounds it. The channel
        // roots the caster, so avoid it in crossfire or with a spray ready.
        if (pair && clear && !afterSpray && kit?.Opener?.Id == "ActionXenoBombard" &&
            gap <= 2.8f && !crossfire && survival > 1.25f && enemy > hit * 2 &&
            ReadyAction(uid, "ActionXenoSprayAcidBoiler") == null &&
            TryCasteAction(uid, brain, uid, "ActionXenoAcidShroud"))
        {
            StartAttackManeuver(uid, brain, RunnerDecision.UsingCasteAbility);
            brain.Exchange = ExchangeDecision.Continue;
            brain.PlanReason = "Shroud the corner while the partner is screened";
            brain.TookHit = false;
            return true;
        }
        var heatshield = (pair || brain.BrokePair) && HasComp<XenoHeatshieldComponent>(uid);
        if (heatshield && PrepareHeatshield(uid, brain, target, now, clear, aligned, screened, gap, fraction))
            return true;
        var warrior = kit?.Opener?.Id == "ActionXenoLunge";
        var gambler = kit?.Preparation?.Id == "CMUActionXenoGamble";
        if (gambler && (pair || brain.BrokePair) && clear &&
            TryGamblerReward(uid, brain, kit!, target, gap, reach, supportOpen, now) &&
            (!_mob.IsAlive(target) || HasComp<ActiveDoAfterComponent>(uid) || HasComp<XenoLeapingComponent>(uid)))
        {
            brain.Decision = RunnerDecision.UsingCasteAbility;
            brain.Exchange = ExchangeDecision.Continue;
            brain.PlanReason = "Use the rolled ability during contact";
            return true;
        }
        var builder = kit?.Stance == CasteStance.DefendWeeds;
        var supportBuilder = builder && kit?.Opener == null && health < 600;
        var fragileBuilder = builder && health < 300;
        var alchemist = kit?.Preparation?.Id == "ActionXenoProduceChemical";
        var lesser = kit?.Preparation?.Id == "ActionLesserDronePlantWeeds";
        // Rapture and melee hits build resin. Spend it when the shield can
        // absorb fire immediately, including on the way out after a down.
        if ((pair || brain.BrokePair) && (supportOpen || clear) &&
            TryComp<XenoReaperComponent>(uid, out var reaper) &&
            reaper.FleshResin >= reaper.CarrionMantleCost && !HasComp<XenoCarrionMantleComponent>(uid))
            TryCasteAction(uid, brain, uid, "ActionXenoCarrionMantle");
        var canRapture = kit?.Opener?.Id == "ActionXenoRapture";
        // Builders and the Gambler have time for a disarm against a
        // healthy lead. After a down, don't spend those same cooldowns
        // on a second tackle when a moving claw sequence will do.
        var tailApproach = UsesTailApproach(kit) &&
                           !(kit?.HomeAction?.Id == "ActionXenoResinHole" && UsefulAttack(uid, target, "ActionXenoThrowParasite"));
        var survivor = brain.BrokePair && brain.DownedMarine != null;
        if (clear && (pair || survivor))
        {
            if (praetorian && !brain.Disengaging && brain.TackleTarget == null && gap <= 6.5f &&
                (gap <= reach || survival > contact && _steering.CanMoveStraightTo(uid, threat)))
            {
                PressPraetorian(uid, brain, kit!, target, threat, velocity, gap, reach, speed, swing, now, weaponId, weapon);
                return true;
            }

            if (kit?.Opener?.Id == "ActionXenoCharge")
            {
                // Absorb the opening volley. Soak counts actual damage, so
                // wait until hits are getting through the shield to use it.
                TryCasteAction(uid, brain, uid, "ActionXenoDefensiveShield");
                if (fraction < 0.97f && brain.IncomingDps > 0)
                    TryCasteAction(uid, brain, uid, "ActionXenoCrusherSoak");
            }

            if (kit?.Opener?.Id is "ActionXenoScreech" or "ActionXenoStomp" &&
                gap <= 6.75f && (gap <= reach || !brain.Disengaging &&
                    survival > contact && _steering.CanMoveStraightTo(uid, threat)))
            {
                PressHeavyContact(uid, brain, kit, target, here, threat, gap, reach, supportOpen, now, weaponId, weapon);
                return true;
            }
        }

        if (kit?.Opener?.Id == "ActionXenoHeadbutt" && clear && (pair || survivor) &&
            TryDefenderPass(uid, brain, kit, target, threat, velocity, gap, reach, speed, now,
                fraction, survival, weaponId, weapon))
            return true;

        var bull = kit?.Attacks.ContainsKey("CMUActionXenoBullGore") == true;
        var venator = kit?.Opener?.Id == "ActionXenoVenatorCorrosiveSpit";
        var closingIn = Vector2.Dot(velocity, Bearing(offset)) > 0.5f;
        var mobile = !HasComp<StunnedComponent>(target);
        var caught = mobile && (gap <= reach || closingIn);
        // A nearby survivor can follow us all the way to cover. If we
        // have time for a cut, fight across its approach. Only interrupt
        // a committed exit when the marine is actually gaining ground.
        var counterRush = survivor && (hedgehog || bull || warrior || gambler || venator) &&
                          brain.TackleTarget == null && mobile &&
                          (!brain.Disengaging || closingIn) && (gap <= 5 || closingIn) &&
                          fraction > 0.14f && survival > 0.55f;
        // A Hivelord can follow the first knockdown with a short cut.
        // The Sapper and Venator can also fire during it. Don't leave
        // cover to start another chase or interrupt a committed tackle.
        var shortCounter = survivor && (resinWalker || sapper || venator && !brain.Disengaging) &&
                           brain.TackleTarget == null && mobile && gap <= reach + 1.25f &&
                           (caught || !brain.Disengaging) && fraction > 0.08f && survival > contact + 0.2f;
        counterRush |= shortCounter;
        var canFollow = survivor && (!brain.Disengaging || counterRush || (heatshield || sapper) && caught);
        // Preserve the opener against the pair. A Spitter that has
        // already fired can follow a close rush while the spit recovers.
        var spitter = kit?.Opener?.Id == "ActionXenoSpit";
        var burrower = kit?.Opener?.Id == "ActionXenoTremor";
        var followSpit = spitter && pair && gap <= 4 && ReadyAction(uid, "ActionXenoSpit") == null;
        var followCombo = hedgehog && counterRush || canFollow && (venator || spitter || bull || burrower);
        // Plate Bash and Tail Swing displace the lead. Close the new
        // gap while both abilities recover instead of switching targets.
        var afterSwing = pair && kit?.Opener?.Id == "ActionXenoPlateBash" && enemy <= hit * 4 &&
                         brain.AbilityUses.ContainsKey("ActionXenoBulwarkTailSwing") &&
                         ReadyAction(uid, "ActionXenoBulwarkTailSwing") == null && clawTime < survival;
        var pressContact = afterSwing || followSpit || followCombo ||
                           pair && (tailApproach || heatshield) ||
                           canFollow && (tailApproach || heatshield || warrior || sapper);
        // Keep a sheltered pin, an earned escape window or a pending
        // last swipe under the normal survival checks below.
        var continuingCombo = followCombo && gap <= reach + 1 && brain.LastClaw?.Target == target;
        var renewPin = heatshield && brain.LastClaw?.Target == target;
        var preservePin = brain.TackleTarget == target && (pair && screened || followCombo && !bull);
        var preserveExit = survivor && !counterRush && !continuingCombo && !renewPin &&
                           (gap > reach || brain.TackleTarget == target || brain.Decision == RunnerDecision.ClosingToStrike);
        var waitingForSwipe = heatshield && enemy <= hit && swing > 0;
        if (preservePin || fraction < 0.4f && (preserveExit || waitingForSwipe))
            pressContact = false;

        // The direct path to a backpedaling marine can clip a corner
        // even while the Lesser has a clear sideways cut. Finish that
        // step or follow a recent hit, then return to normal pathfinding
        // if we still haven't caught up. Each step checks its own path.
        var followCut = lesser && gap <= 3 && (brain.CombatPosition != null && now < brain.NextPositionReview ||
            brain.LastClaw is {} cut && cut.Target == target && now - cut.Time < TimeSpan.FromSeconds(1.5));
        // The Lesser needs four or five disarms. The Alchemist builds
        // its injection and the Reaper its next mantle with real hits.
        if ((lesser || alchemist || canRapture || pressContact) && clear && (pair || survivor) &&
            gap <= 6.5f && (gap <= reach || followCut || _steering.CanMoveStraightTo(uid, threat)) &&
            !(alchemist && brain.BrokePair && brain.Disengaging))
        {
            // A hit invalidates the current cut, even during a disarm.
            // Keep the actual claw cooldown and tackle progress intact.
            if (brain.TookHit && (alchemist || tailApproach || heatshield || warrior || sapper || followCombo || followSpit))
                brain.NextPositionReview = default;

            // A stationary guard won't close the remaining distance for
            // us. After the opening cut, use the clear approach for a
            // disarm until the guard moves or the partner lands a hit.
            if (tailApproach && aligned && now >= brain.NextPositionReview && brain.IncomingHits.Count == 0 &&
                brain.LastClaw == null && brain.TackleTarget == null && gap > reach &&
                velocity.LengthSquared() < 0.16f && _physics.GetMapLinearVelocity(uid).LengthSquared() > 0.16f)
            {
                CloseBehindLead(uid, brain, target, reach, now, "Intercept the stationary guard for a disarm");
                return true;
            }

            if (gambler && gap >= 2.3f && now >= kit!.NextPreparation)
            {
                var rolled = TryCasteAction(uid, brain, uid, "CMUActionXenoGamble");
                kit.NextPreparation = now + TimeSpan.FromSeconds(rolled ? 8 : 1);
            }

            // Fire a recovered cast before the next claw and keep the
            // same movement order during its own cooldown.
            if ((followSpit || followCombo) && gap <= (spitter ? 6 : 5) &&
                TryMobileCast(uid, brain, kit!, target, gap, now) && !_mob.IsAlive(target))
                return true;

            // The Heatshield needs a pin to ignite. The Sapper can
            // pin a lone pursuer while its spread recharges. Avoid a
            // fresh multi-hit disarm when already losing the exchange.
            var pinLead = pair && tailApproach &&
                (!crossfire || fraction >= 0.6f || brain.TackleTarget == target || brain.IncomingHits.Count == 0);
            // A fresh spread can be followed by a disarm. When the
            // spread is spent, keep moving and follow up the mine.
            var pinSapper = sapper && (!shortCounter || ReadyAction(uid, "ActionXenoAcidShotgun") != null);
            if ((pinLead || heatshield || pinSapper || bull && !counterRush) &&
                gap <= reach + 0.35f && enemy > hit * 2 &&
                TryIsolate(uid, brain, target, velocity, gap, reach, now, enemy, hit, fraction, supportOpen))
            {
                brain.Disengaging = false;
                brain.NextThink = now + _time.TickPeriod;
                return true;
            }
            if (alchemist && survivor && gap <= reach + 0.5f && enemy > hit * 3 &&
                TryIsolate(uid, brain, target, velocity, gap, reach, now, enemy, hit, fraction, false))
                return true;
            if (brain.EscapePoint != null || brain.Decision != RunnerDecision.Pressing)
                StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
            brain.Exchange = ExchangeDecision.Continue;
            brain.TookHit = false;
            brain.Disengaging = false;
            brain.NextThink = now + _time.TickPeriod;
            brain.PlanReason = heatshield ? "Close behind the tail slam" :
                sapper ? "Catch the survivor between mine blasts" :
                spitter ? "Follow the spit with acid and claws" :
                venator ? "Keep the survivor within corrosive spit range" :
                bull ? "Catch the survivor after Gore" :
                burrower ? "Stay in reach while Tremor recovers" :
                afterSwing ? "Follow the tail swing with claws" :
                hedgehog ? "Fire spikes while closing on the pursuer" :
                warrior ? "Follow the survivor with punches and claws" :
                canRapture ? "Follow Rapture with swipes to build Carrion Mantle" :
                alchemist ? "Build an injection with moving swipes" : "Cut across pursuit between tail and claw hits";
            if (sapper && gap <= 3.5f)
                TryMobileCast(uid, brain, kit!, target, gap, now);
            if (_mob.IsAlive(target) && weapon.NextAttack <= now)
            {
                var slammed = heatshield && gap <= 2.3f && TryCasteAction(uid, brain, target, "ActionXenoTailSlam");
                if (!slammed && gap <= reach)
                    Slash(uid, brain, target, weaponId, weapon);
            }
            if (!sapper && _mob.IsAlive(target) && gap <= (canRapture ? 3 : 2.3f))
                TryMobileCast(uid, brain, kit!, target, gap, now);
            var recovery = MathF.Max(0, (float)(weapon.NextAttack - now).TotalSeconds);
            if (_mob.IsAlive(target) &&
                !CrossPursuit(uid, brain, threat, velocity, reach, recovery, speed, now, HasComp<StunnedComponent>(target)))
                PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
            return true;
        }
        var weave = crossfire && clear && brain.TackleTarget == null &&
            (builder && kit?.Opener == null || heatshield ||
             kit is { Stance: CasteStance.Skirmish, PressMelee: false }) &&
            (health < 300 || velocity.LengthSquared() > 0.36f || resinWalker &&
                TryComp<TackleComponent>(uid, out var disarm) && disarm.StunMin < TimeSpan.FromSeconds(5));
        if (weave && gap > 2.3f && gap <= 6.5f && fraction > 0.5f && clawTime < survival &&
            _steering.CanMoveStraightTo(uid, threat))
        {
            if (brain.Decision != RunnerDecision.ClosingToStrike || brain.EscapePoint != null)
            {
                StartAttackManeuver(uid, brain, RunnerDecision.ClosingToStrike);
                brain.CombatPosition = null;
            }
            if (CrossPursuit(uid, brain, threat, velocity, reach, swing, speed, now, passing: fragileBuilder))
            {
                brain.PlanReason = "Cross both firing lines while closing";
                brain.Exchange = ExchangeDecision.Continue;
                brain.TookHit = false;
                brain.NextThink = now + _time.TickPeriod;
                return true;
            }
        }
        // A moving pursuer can close the gap for a builder. Meet that
        // approach before the pair splits instead of repeatedly giving
        // up a corner when one marine gains sight.
        if (supportBuilder && pair && clear && gap > 2.3f && gap <= 6.5f && fraction > 0.5f &&
            Vector2.Dot(velocity, Bearing(offset)) > 0.6f && clawTime < survival &&
            _steering.CanMoveStraightTo(uid, threat))
        {
            CloseBehindLead(uid, brain, target, reach, now, "Intercept the pursuer before it can split off");
            return true;
        }
        // The partner can fire throughout a pounce. Keep moving as claws recover.
        var lurker = TryComp<CMULurkerCombatComponent>(uid, out var stalker) && !stalker.Vampire;
        var vampire = stalker?.Vampire == true;
        var oppressor = kit?.Opener?.Id == "ActionXenoTailSeize";
        // Flurry and Jab can leave the target one claw from critical.
        // Move with the knockback before the partner gets a clear lane.
        var finishRush = vampire && enemy <= baseHit * 1.35f;
        var afterSeize = oppressor && ReadyAction(uid, "ActionXenoDislocate") == null;
        var runner = kit == null && IsRunner(uid);
        if (runner && (pair || brain.Ambush != null) &&
            RunAmbush(uid, brain, target, threat, offset, clear, observed, supportOpen, gap, reach,
                swing, enemy, hit, fraction, remaining, speed, now, weaponId, weapon))
            return true;
        var acider = kit?.Stance == CasteStance.Skirmish && IsAcider(uid);
        // After a down, both Lurker strains can strike the remaining marine
        // immediately. Preserve a committed disarm or an ongoing escape.
        var followPin = stalker != null && brain.BrokePair && !brain.Disengaging && brain.TackleTarget == null;
        // Keep the Runner's sheltered tackle sequence when the partner
        // cannot fire. In the open, use that time for damaging hits.
        if ((runner || acider || followPin) && clear && (pair || brain.BrokePair && brain.DownedMarine != null) &&
            gap <= 6.5f && (gap <= reach || _steering.CanMoveStraightTo(uid, threat)) &&
            !(runner && pair && !supportOpen && gap <= reach + 0.4f))
        {
            // A full-speed Runner needs the rest of the stride to
            // reverse. A hit alone shouldn't interrupt that turn.
            if (!runner && brain.TookHit)
                brain.NextPositionReview = default;
            var pinnedLead = HasComp<StunnedComponent>(target);
            // A successful leap roots the Runner too. Interrupt point-blank
            // contact before taking fire, or save the leap for the survivor.
            var ambush = gap < 0.5f && brain.IncomingHits.Count == 0 && brain.LastClaw == null;
            if (runner && !pinnedLead && gap > 0.01f &&
                (ambush || brain.BrokePair && (gap <= reach + 1.2f || canLeap)) &&
                Launch(uid, brain, target, offset, false))
            {
                brain.Exchange = ExchangeDecision.Continue;
                brain.PlanReason = ambush ? "Pin on first contact" : "Pounce on the remaining pursuer";
                brain.TookHit = false;
                return true;
            }
            if (brain.EscapePoint != null || brain.Decision != RunnerDecision.Pressing)
                StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
            brain.Exchange = ExchangeDecision.Continue;
            brain.TookHit = false;
            brain.Disengaging = false;
            brain.NextThink = now + _time.TickPeriod;
            brain.PlanReason = acider ? "Keep applying acid between turns" : "Cross the pursuit between swipes";
            if (swing <= 0 && gap <= reach)
                Slash(uid, brain, target, weaponId, weapon);
            else if (runner)
                TryRunnerStrike(uid, brain, target, gap);
            else if (vampire)
                TryVampireFollowUp(uid, brain, target, gap, reach);
            else if (gap <= 2.3f)
                TryCasteAction(uid, brain, target, "ActionXenoTailStab");

            var recovery = MathF.Max(0, (float)(weapon.NextAttack - now).TotalSeconds);
            if (_mob.IsAlive(target) &&
                !CrossPursuit(uid, brain, threat, velocity, reach, recovery, speed, now, pinnedLead))
                PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
            return true;
        }
        // The Lurker's pounce only pins while invisible. An aligned
        // pursuit is an opportunity to interrupt the front marine before
        // the two split, even if there is no screened approach.
        if (lurker && pair && clear && canLeap && aligned && fraction > 0.65f &&
            enemy > hit * 3 && !HasComp<StunnedComponent>(target) &&
            (HasComp<Content.Shared._RMC14.Xenonids.Invisibility.XenoActiveInvisibleComponent>(uid) ||
             TryCasteAction(uid, brain, target, "ActionXenoTurnInvisible")) &&
            Launch(uid, brain, target, offset, false))
        {
            brain.PlanReason = "Pin the lead before the marines split";
            brain.Exchange = ExchangeDecision.Continue;
            brain.TookHit = false;
            brain.NextThink = now + _time.TickPeriod;
            return true;
        }
        // Light melee forms need a short approach where the other marine cannot
        // cover the landing. A close counter or a wounded target takes priority.
        if ((runner || lurker) && crossfire && clear && gap > reach + 1.5f &&
            enemy > hit * 3 && now >= brain.ClosePassUntil &&
            FightFromCorner(uid, brain, target, threat, clear, gap, reach, swing, 0, false, now, true))
            return true;
        // A pounce alone wears off well before a healthy marine falls.
        // A fresh leap can reset tackle progress when the marine falls
        // again. Finish the existing sequence if it is still in reach.
        if (runner && pair && !supportOpen && clear && gap <= reach + 0.4f && enemy > meleeDps * 3.5f)
        {
            var building = TackleProgress(uid, target, now) > 0;
            TimeSpan? pinned = TryComp<LeapIncapacitatedComponent>(target, out var pin) && pin.RecoverAt > now
                ? pin.RecoverAt : null;
            if ((building || pinned != null && fraction >= 0.6f) &&
                (pinned is {} until ? !HeldThrough(target, until + TimeSpan.FromSeconds(0.15)) :
                    !HasComp<StunnedComponent>(target)) &&
                TryIsolate(uid, brain, target, velocity, gap, reach, now, enemy, hit, fraction, supportOpen,
                    pinnedUntil: pinned, finishPin: true))
                return true;
        }
        if ((lurker || runner) && pair && clear && gap <= reach + (lurker ? 0.65f : 0) &&
            HasComp<StunnedComponent>(target))
        {
            brain.Decision = RunnerDecision.Pressing;
            brain.Exchange = ExchangeDecision.Continue;
            brain.TookHit = false;
            if (lurker)
            {
                brain.PlanReason = "Stay in reach through the pounce";
                brain.NextThink = now + _time.TickPeriod;
            }
            if (weapon.NextAttack <= now && gap <= reach)
                Slash(uid, brain, target, weaponId, weapon);
            else if (lurker && weapon.NextAttack <= now && gap <= 2.3f)
                TryCasteAction(uid, brain, target, "ActionXenoTailStab");
            else if (runner)
                TryRunnerStrike(uid, brain, target, gap);
            if (_mob.IsAlive(target))
                PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
            return true;
        }
        // The second pounce can interrupt a recovering marine within
        // claw reach. Don't run out to a launch point to use it.
        if (runner && pair && clear && !HasComp<StunnedComponent>(target) &&
            gap > 0.01f && gap <= reach + 0.8f && (swing > 0 || enemy > hit) &&
            Launch(uid, brain, target, offset, false))
        {
            brain.Exchange = ExchangeDecision.Continue;
            brain.PlanReason = "Pounce before the lead marine clears the corner";
            brain.TookHit = false;
            return true;
        }
        var toxic = kit?.Attacks.ContainsKey("ActionXenoToxicSlash") == true;
        var exposedCaster = kit is { Stance: CasteStance.FireAndMove or CasteStance.Artillery } && !toxicPass;
        // A healthy disarmer can intercept before the marines split. Reassess on incoming damage.
        var directDisarm = heatshield || alchemist || acider || builder && health >= 300 && kit?.Opener == null;
        if (directDisarm && (screened || aligned && fraction > 0.8f && brain.IncomingHits.Count < 2) &&
            clear && gap > reach &&
            fraction >= 0.6f && clawTime < (heatshield ? 1.8f : 1.6f) && clawTime + 0.8f < survival &&
            brain.TackleTarget == null && _steering.CanMoveStraightTo(uid, threat))
        {
            CloseBehindLead(uid, brain, target, reach, now, "Intercept for a quick disarm");
            return true;
        }
        // A long tackle sequence needs space on the sheltered side
        // of the bend. Let the lead close the last few tiles there.
        if (pair && clear && fraction >= 0.75f && (alchemist || resinWalker) &&
            brain.FightingCorner != null && now < brain.CornerDeadline && brain.TackleTarget == null &&
            gap > reach + 0.15f && gap < 3.6f && brain.IncomingHits.Count > 0 &&
            Vector2.Dot(velocity, Bearing(offset)) > 0.6f &&
            DrawAroundBend(uid, brain, here, threat, now, reach))
            return true;
        var lightSkirmisher = kit is { Stance: CasteStance.Skirmish, PressMelee: false, Preparation: null };
        var defender = kit?.Opener?.Id == "ActionXenoHeadbutt";
        var heavyTackler = bull || heatshield;
        // Once a pursuer has crossed the bend, meet it in reach. Turning
        // back into the corridor costs a slower caste another full crossing.
        if ((alchemist || resinWalker) && pair && clear && gap <= 2.8f && gap > reach &&
            !supportOpen && Vector2.Dot(velocity, Bearing(offset)) > 0.6f &&
            clawTime < 0.45f && clawTime < survival && fraction >= 0.45f)
            brain.ClosePassUntil = now + TimeSpan.FromSeconds(0.6);
        if ((builder || lurker || vampire || oppressor || heavyTackler || defender || lightSkirmisher || exposedCaster || alchemist ||
             fraction < 0.6f || survival < finish) &&
            clear && brain.BrokePair &&
            CounterSurvivor(uid, brain, target, velocity, gap, reach, now, enemy, hit, fraction, kit, speed, approachSpeed))
            return true;
        // Losing sight for one step as the survivor changes lanes isn't a
        // safe exit. Stay by the last obstruction until the turn resolves.
        // If the survivor steps behind a solid corner, a wounded brawler
        // already has an exit. Don't run across the room just because
        // the short contact timer elapsed. Recheck on sight or damage.
        var shelter = (vampire || oppressor || heatshield) && fraction < 0.8f &&
                      now - brain.SeenAt < brain.BreakContactTime * 3;
        if (brain.BrokePair && !clear && !brain.TookHit && (now < brain.HoldCornerUntil || shelter) &&
            CoverAt(threat, here) == 3 &&
            !HasComp<Content.Shared._RMC14.Xenonids.Burrow.XenoBurrowComponent>(uid))
        {
            brain.Exchange = ExchangeDecision.Withdraw;
            if (brain.Disengaging && (now < brain.PursuitUntil || brain.ScreenedExit != null ||
                    sapper) &&
                TryExtendScreenedExit(uid, brain, now))
                return true;
            if (brain.Decision != RunnerDecision.HoldingCover)
                StartAttackManeuver(uid, brain, RunnerDecision.HoldingCover);
            brain.PlanReason = "Hold the screened corner while the survivor changes lanes";
            brain.NextThink = now + _time.TickPeriod * 2;
            return true;
        }
        // After the shield and blast, Psychic Crush would leave the
        // Warlock channeling under fire for several seconds. A close
        // survivor can be disarmed before the channel would finish.
        // A Warrior with its lunge spent can also interrupt a close
        // pursuit. Finish the disarm even if the lunge recovers.
        var spentLunge = warrior && (brain.TackleTarget == target ||
            !brain.Disengaging && ReadyAction(uid, "ActionXenoLunge") == null);
        if (brain.BrokePair && clear && (spentLunge || kit?.Opener?.Id == "CMUActionXenoPsychicCrush") &&
            (brain.TackleTarget == target || fraction > 0.5f && enemy > baseHit * 3) &&
            gap < 5 && _steering.CanMoveStraightTo(uid, threat) &&
            TryIsolate(uid, brain, target, velocity, gap, reach, now, enemy, hit, fraction, false))
            return true;
        // A Carrier or Reaper has more health for a counter than a Drone.
        // Let the normal trade calculation handle the heavier support forms.
        var vulnerable = warrior || gambler || builder && health < 600 || lurker || vampire ||
                         heavyTackler || lightSkirmisher || exposedCaster || alchemist ||
                         kit == null && !HasComp<CMULurkerCombatComponent>(uid);
        if (brain.BrokePair && brain.DownedMarine != null && vulnerable)
        {
            // A gap in incoming fire while rounding a corner isn't a new health budget.
            // Recommit for a quick finish or after recovering enough to trade again.
            const float pressure = 0.52f;
            var wounded = observed && enemy < enemyLimit.Value.Float() * 0.45f;
            var quickFinish = wounded && clear && finish < MathF.Min(1.6f, survival - 0.2f);
            var losing = brain.IncomingHits.Count >= 2 && survival < finish && fraction < 0.6f;
            // If the last marine will get back up before we can finish,
            // spend the end of our own tackle on the run to cover. Waiting
            // for the first hit can cost a wounded caste its entire exit.
            var held = clear && HasComp<StunnedComponent>(target);
            // If the pursuer breaks through, spend the pounce on time
            // to get away, not a second exchange on a sliver of health.
            if (runner && clear && !held && !quickFinish && fraction < 0.4f && enemy > hit * 3 &&
                gap > 0.01f && (gap <= reach || canLeap && gap <= 3.5f && now < brain.PursuitUntil) &&
                Launch(uid, brain, target, offset, true))
            {
                brain.Disengaging = true;
                brain.Exchange = ExchangeDecision.Withdraw;
                brain.PlanReason = "Interrupt the pursuer before leaving cover";
                brain.NextThink = now + _time.TickPeriod;
                return true;
            }
            if (runner && brain.Decision == RunnerDecision.RetreatPounce && brain.Disengaging)
            {
                FinishRetreatPounce(uid, brain, target, offset, clear, now);
                return true;
            }
            // Once the last marine has taken a claw, the Heatshield
            // can renew the knockdown before the marine can fire again.
            var renew = heatshield && brain.TackleTarget == target && gap <= reach + 0.3f &&
                (brain.AbilityUses.ContainsKey("ActionXenoSelfImmolate") || HasComp<XenoThermoregulatingComponent>(uid) ||
                 brain.LastClaw is {} strike && strike.Target == target || TackleProgress(uid, target, now) > 0);
            var leavingStun = held && !renew && fraction < 0.4f && enemy > hit * 3 &&
                              (brain.Disengaging || brain.TackleTarget == target &&
                               _effects.TryGetTime(target, SharedStunSystem.ParalyzeId, out var stun) &&
                               stun.EndEffectTime is {} end && end - now <= TimeSpan.FromSeconds(heavyTackler ? 4.5 : 1.55) &&
                               finish > (end - now).TotalSeconds + 0.35);
            // Only one marine can still fire. An in-progress disarm can
            // be faster than running to a wall, even below the usual
            // retreat threshold. Reassess as the knockdown wears off.
            var cornered = (supportBuilder || gambler) && gap <= reach + 0.65f &&
                (fraction > 0.3f || Vector2.Dot(velocity, Bearing(offset)) > 0.6f || brain.Disengaging && gap <= reach);
            var canPin = heatshield || lurker || alchemist || kit?.Preparation?.Id == "ActionXenoStoreAcid";
            var intercept = (heatshield || lurker || kit?.Preparation?.Id == "ActionXenoStoreAcid") && gap <= reach + 1.25f;
            var closeControl = hedgehog || bull || toxic && !toxicPass || sapper ||
                canPin && (intercept || brain.TackleTarget == target) ||
                cornered || (supportBuilder || gambler) && brain.TackleTarget == target ||
                kit?.Opener?.Id is "ActionXenoSpit" or "ActionXenoBombard";
            // A previously screened exit may now have a pursuer in reach.
            // Avoid another run into a dead end when a counter is viable.
            var caughtUp = cornered || intercept || (hedgehog || acidCaster || sapper) &&
                (gap <= reach || brain.Decision == RunnerDecision.Recovering && gap <= reach + 0.4f);
            if (!leavingStun && clear && closeControl &&
                (brain.TackleTarget == target || enemy > hit * 3 &&
                    (caughtUp && fraction > 0.2f ||
                        !brain.Disengaging && fraction > 0.32f && gap <= reach + 1.25f)) &&
                TryComp<TackleComponent>(uid, out var takedown))
            {
                var attempts = TackleProgress(uid, target, now);
                var secondsPerAttack = hit / meleeDps;
                var earliest = clawTime + Math.Max(0, takedown.Min - attempts - 1) * secondsPerAttack;
                if ((held || earliest < survival) &&
                    TryIsolate(uid, brain, target, velocity, gap, reach, now, enemy, hit, fraction, false))
                {
                    brain.Disengaging = false;
                    return true;
                }
            }
            // There is no second burst until the spread recharges.
            // Keep the exit even if the mine left us healthy.
            var spentSpread = sapper && ReadyAction(uid, "ActionXenoAcidShotgun") == null;
            if (quickFinish || fraction >= pressure + 0.14f && !spentSpread || held && !leavingStun)
            {
                brain.Disengaging = false;
                brain.LastExposed = null;
                brain.Refuge = null;
            }
            else if (!brain.Disengaging && (fraction < pressure || losing || spentSpread))
            {
                brain.Disengaging = true;
                brain.TackleTarget = null;
                brain.NextScreenedExit = default;
                brain.CombatPosition = null;
                brain.NextPositionReview = default;
            }

            if (brain.Disengaging)
            {
                // Don't keep issuing a failed retreat into a dead end. Try to
                // knock down the pursuer if it caught us in the pocket.
                if (clear && !held && kit?.Stance == CasteStance.DefendWeeds &&
                    (brain.TackleTarget == target || brain.Decision == RunnerDecision.Recovering && gap <= reach + 0.4f) &&
                    TryIsolate(uid, brain, target, velocity, gap, reach, now, enemy, hit, fraction, false))
                    return true;
                LeaveSurvivor(uid, brain, target, threat, here, clear, observed, now);
                return true;
            }
        }
        if (saveDash && pair && clear && gap > reach + 0.5f && gap <= 5f &&
            brain.TackleTarget == null && ReadyLeap(uid) != null && _steering.CanMoveStraightTo(uid, threat))
        {
            TryMobileCast(uid, brain, kit!, target, gap, now);
            if (_mob.IsAlive(target))
                CloseBehindLead(uid, brain, target, reach, now, "Spray the approach and save the dash for cover");
            return true;
        }
        // A stationary channel gives the partner a free shot. Keep up
        // short casts between swipes while the partner has sight.
        if (praetorian && clear && supportOpen &&
            gap <= reach + 0.5f && brain.TackleTarget == null && (saveDash || ReadyLeap(uid) == null))
        {
            if (brain.Decision != RunnerDecision.Pressing || brain.EscapePoint != null)
                StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
            brain.Exchange = ExchangeDecision.Continue;
            brain.PlanReason = "Keep the acid on the lead between swipes";
            brain.TookHit = false;
            brain.NextThink = now + _time.TickPeriod;
            TryMobileCast(uid, brain, kit!, target, gap, now);
            if (weapon.NextAttack <= now && gap <= reach && _mob.IsAlive(target))
                Slash(uid, brain, target, weaponId, weapon);
            if (_mob.IsAlive(target))
                PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
            return true;
        }
        if (sapper && pair && crossfire && gap > 4.25f && gap <= 6.5f && kit!.SequenceTarget == target &&
            now < kit.SequenceUntil && Vector2.Dot(velocity, Bearing(offset)) > 0.1f &&
            !HasComp<XenoCaughtInTrapComponent>(target) &&
            CrossPursuit(uid, brain, threat, velocity, 4, swing, speed, now, passing: true))
        {
            brain.Decision = RunnerDecision.ClosingToStrike;
            brain.PlanReason = "Draw the lead across the snare";
            brain.Exchange = ExchangeDecision.Continue;
            brain.TookHit = false;
            brain.NextThink = now + _time.TickPeriod;
            return true;
        }
        // The snare holds the target at tail range before it is in
        // claw range. Start the melee recovery on the way into the spread.
        if (pair && sapper && clear && gap <= 2.3f && swing <= 0 && kit!.MineTarget == target &&
            now < kit.BlastAt && HasComp<XenoCaughtInTrapComponent>(target) &&
            TryCasteAction(uid, brain, target, "ActionXenoTailStabBoiler"))
        {
            if (!_mob.IsAlive(target))
                return true;
            swing = MathF.Max(0, (float)(weapon.NextAttack - now).TotalSeconds);
        }
        if (pair && sapper && BreakAfterSpread(uid, brain, kit!, target, now, enemy, clear))
            return true;
        if (pair && kit?.FollowUp?.Id == "ActionXenoVenatorAcidBlob" &&
            TryComp<UserAcidedComponent>(target, out var coating) && AcidCanFinish(coating, enemy))
        {
            // The wounded marine can still shoot until the acid ticks.
            // Start crossing toward the partner during that last cooldown
            // if it has already closed the distance to a disarm.
            // A close partner can cross the lead between support scans.
            // Refresh a visible contact before committing to the turn.
            if (brain.SupportingMarine is {} chaser && fraction > 0.25f &&
                _interaction.InRangeUnobstructed(uid, chaser, 3.6f) &&
                !HeldThrough(chaser, now + TimeSpan.FromSeconds(0.4)) &&
                _steering.CanMoveStraightTo(uid, _xform.GetMapCoordinates(chaser)))
            {
                brain.SupportPosition = _xform.GetMapCoordinates(chaser);
                var range = _range.RMCGetUserDisarmRange(uid, chaser, weapon);
                if (brain.EscapePoint != null || brain.Decision != RunnerDecision.ClosingToStrike)
                {
                    StartAttackManeuver(uid, brain, RunnerDecision.ClosingToStrike);
                    brain.CombatPosition = null;
                }
                if (CrossPursuit(uid, brain, brain.SupportPosition, Vector2.Zero, range, swing, speed, now,
                    alternate: threat))
                {
                    brain.NextThink = now + _time.TickPeriod;
                    brain.TookHit = false;
                    brain.PlanReason = "Cross toward the partner while the acid finishes the pass";
                    brain.Exchange = ExchangeDecision.Continue;
                    return true;
                }
            }
            WithdrawBeforeImpact(uid, brain, target, now, clear, "Break contact while the acid finishes the pass");
            return true;
        }
        // Close while the snare keeps both targets in the spread.
        var spreadRange = sapper && kit!.MineTarget == target && now < kit.BlastAt ? 1.45f : 1.15f;
        if (pair && sapper && clear && gap > spreadRange && gap <= 6 &&
            (screened || aligned || kit!.SequenceTarget == target && gap <= 4.25f || gap < 3 && now < kit.HoldUntil) &&
            fraction > 0.4f && (kit!.SequenceTarget == target && now < kit.SequenceUntil || now < kit.HoldUntil) &&
            ReadyAction(uid, "ActionXenoAcidShotgun") != null && _steering.CanMoveStraightTo(uid, threat))
        {
            CloseBehindLead(uid, brain, target, 1.1f, now, "Close behind the snare while the mine arms");
            return true;
        }
        if (sapper && pair && !clear && now < kit!.HoldUntil && CoverFromThreats(brain, threat, here) == 3 &&
            ReadyAction(uid, "ActionXenoAcidShotgun") != null)
        {
            if (brain.Decision != RunnerDecision.AmbushingCorner)
                StartAttackManeuver(uid, brain, RunnerDecision.AmbushingCorner);
            brain.TookHit = false;
            brain.Exchange = ExchangeDecision.Continue;
            brain.PlanReason = "Catch the first pursuer after the mine";
            brain.NextThink = now + _time.TickPeriod * 2;
            return true;
        }
        // As soon as the bend opens, close on the wounded front marine.
        // Running to the next room would expose us for the entire crossing.
        var interceptMine = sapper && pair && clear && now < kit!.HoldUntil && gap <= 5.25f &&
            fraction > 0.5f && enemy < enemyLimit.Value.Float() &&
            ReadyAction(uid, "ActionXenoAcidShotgun") != null;
        if (interceptMine)
            ranged = false;
        // The snare and mine leave both pursuers wounded. Spend the spread
        // at contact instead of backing down the entire corridor on cooldown.
        if (clear && (pair || brain.BrokePair) && kit?.Opener?.Id == "ActionXenoDeployTraps" &&
            gap <= 1.85f && now >= kit.NextAbility && TryCasteAction(uid, brain, target, "ActionXenoAcidShotgun"))
        {
            kit.NextAbility = now + TimeSpan.FromSeconds(0.35);
            kit.SequenceTarget = null;
            brain.ClosePassUntil = now + TimeSpan.FromSeconds(0.7);
            brain.NextThink = now + _time.TickPeriod;
            if (pair && kit.MineTarget == target && now < kit.BlastAt && HasComp<XenoCaughtInTrapComponent>(target))
            {
                WithdrawBeforeImpact(uid, brain, target, now, clear, "Start moving as the spread lands");
                return true;
            }
        }
        // Follow the lead through each disarm or claw cooldown. Builders
        // with a separate opener still need to finish their combo first.
        var slowed = HasComp<Content.Shared._RMC14.Slow.RMCSlowdownComponent>(target);
        var reaping = canRapture && slowed;
        var gored = bull && slowed;
        // Injection uses the chemicals from the first claw. Its own
        // cooldown lets the Alchemist spend them without delaying a tackle.
        if (alchemist && clear && (pair || brain.BrokePair) && gap <= 2.3f &&
            TryMobileCast(uid, brain, kit!, target, gap, now) && !_mob.IsAlive(target))
            return true;
        // Stay in reach of the wounded marine after a point-blank spread.
        // A fresh multi-hit disarm would waste the opening.
        var followSpread = sapper && pair && clear && gap <= 2.5f &&
                           ReadyAction(uid, "ActionXenoAcidShotgun") == null &&
                           (now < kit!.HoldUntil || enemy < enemyLimit.Value.Float() * 0.7f);
        // Once the blob lands, keep moving with the coated target as the
        // stun ends. Stepping back to casting range exposes us to both.
        var followAcid = pair && clear && gap <= 2.5f && kit?.FollowUp?.Id == "ActionXenoVenatorAcidBlob" &&
                         HasComp<UserAcidedComponent>(target) && ReadyAction(uid, "ActionXenoVenatorAcidBlob") == null &&
                         enemy < enemyLimit.Value.Float() * 0.7f;
        // A recovering lead can walk out of reach during the last cooldown.
        // Re-evaluate this before resuming a disarm or choosing a sidestep.
        var finishingSwipe = pair && clear && enemy <= hit && gap <= reach + 0.55f &&
            (builder || heavyTackler || alchemist) && brain.LastClaw is {} recent &&
            recent.Target == target && now - recent.Time <= DamageWindow;
        if (finishingSwipe)
        {
            brain.TackleTarget = null;
            if (remaining > 0 && clawTime + 0.15f < survival)
            {
                if (brain.EscapePoint != null || brain.Decision != RunnerDecision.Pressing)
                    StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
                brain.Exchange = ExchangeDecision.Finish;
                brain.PlanReason = "Stay in reach for the last swipe";
                brain.TookHit = false;
                brain.NextThink = now + _time.TickPeriod;
                if (gap <= reach && swing <= 0)
                    Slash(uid, brain, target, weaponId, weapon);
                if (_mob.IsAlive(target))
                    PositionForContact(uid, brain, target, velocity, reach, 0, now, swing > 0.2f && supportOpen);
                return true;
            }
        }
        var keepPounce = runner && brain.LastClaw is {} pass && pass.Target == target &&
                          now - pass.Time < TimeSpan.FromSeconds(1) && enemy > hit;
        var tracking = brain.TackleTarget == target && FollowThroughTackle(kit) ||
                       followSpread || followAcid || keepPounce || afterSpray;
        if (pair && clear && !finishingSwipe && (warrior || reaping || defender || heavyTackler || tracking) &&
            brain.EscapePoint == null && gap <= reach + 0.35f && swing > 0 &&
            (enemy <= enemyLimit.Value.Float() * 0.65f || heavyTackler || tracking))
        {
            brain.TookHit = false;
            brain.Exchange = ExchangeDecision.Continue;
            brain.Decision = RunnerDecision.Pressing;
            brain.PlanReason = "Sidestep during claw recovery";
            PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
            if (alchemist || acider)
                brain.NextThink = now + _time.TickPeriod;
            if (weapon.NextAttack < brain.NextThink)
                brain.NextThink = weapon.NextAttack;
            return true;
        }
        var warriorFinish = warrior && pair && enemy <= weapon.Damage.GetTotal().Float() * 1.35f &&
                            gap <= 3.25f && clawTime + 0.18f < survival;
        // After a reflection the Warlock can land a tail and claw before
        // Psychic Crush would release on the marine's old tile.
        var psychic = kit?.Opener?.Id == "CMUActionXenoPsychicCrush";
        var finishDamage = baseHit * 1.15f;
        if (psychic && gap < 5 && TryComp<XenoTailStabComponent>(uid, out var tail))
        {
            var tailDamage = tail.TailDamage;
            finishDamage = baseHit + tailDamage.GetTotal().Float();
        }
        var rangedFinish = ranged && (pair || brain.BrokePair) && enemy <= finishDamage &&
                           gap < 8 && (psychic || availableRange < gap) &&
                           MathF.Max(swing, MathF.Max(0, gap - reach) / speed) + 0.35f < survival;
        // Headbutt or Tremor bought contact. If the target only has a few
        // hits left, stay on its far shoulder during the remaining cooldowns.
        var followImpact = pair && (defender || kit?.Opener?.Id == "ActionXenoTremor" || finishRush || afterSeize || followSpread) &&
                           gap < reach + 0.75f && (followSpread || enemy <= baseHit * (afterSeize ? 5 : 4)) &&
                           (clawTime + 0.15f < survival || gap <= reach && swing <= 0 && enemy <= hit);
        if (clear && (warriorFinish || rangedFinish || followImpact))
        {
            if (previous != ExchangeDecision.Finish || brain.EscapePoint != null)
            {
                StartAttackManeuver(uid, brain, RunnerDecision.ClosingToStrike);
                brain.CombatPosition = null;
            }
            brain.Exchange = ExchangeDecision.Finish;
            brain.TookHit = false;
            brain.PlanReason = warriorFinish ? "Finish the lunge before breaking away" :
                followImpact ? "Stay with the wounded marine after impact" :
                "Close for a last swipe while the ranged attack recovers";
            brain.NextThink = now + _time.TickPeriod * 2;
            if (swing <= 0)
            {
                if (gap <= reach)
                    Slash(uid, brain, target, weaponId, weapon);
                else if (gap <= 2.3f && defender)
                    TryCasteAction(uid, brain, target, "ActionXenoTailSlam");
                else if (gap <= 2.3f && kit?.Attacks.ContainsKey("ActionXenoTailStab") == true)
                    TryCasteAction(uid, brain, target, "ActionXenoTailStab");
            }
            if (_mob.IsAlive(target))
                PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
            return true;
        }
        // Keep the focus in reach. Displace the partner, including with the
        // Berserker's healing Clothesline, while continuing the current pass.
        var displacement = kit?.Attacks.ContainsKey("ActionXenoFling") == true ? "ActionXenoFling" :
            kit?.Attacks.ContainsKey("ActionXenoClothesline") == true && (remaining < health * 0.7f || _rage.GetRage(uid) >= 3)
                ? "ActionXenoClothesline" : null;
        if (supportOpen && brain.SupportingMarine is {} partner && displacement != null && kit != null &&
            now >= kit.NextAbility && _interaction.InRangeUnobstructed(uid, partner, 1.5f) &&
            TryCasteAction(uid, brain, partner, displacement))
        {
            kit.NextAbility = now + TimeSpan.FromSeconds(0.2);
            brain.NextThink = now + _time.TickPeriod;
            brain.Decision = RunnerDecision.UsingCasteAbility;
            brain.PlanReason = "Fling the partner away from the wounded marine";
            return true;
        }
        // Support forms without an opener need control. When a short-ranged
        // specialist has already spent its burst, don't kite at arm's length.
        var slowedByRapture = reaping && clear && gap <= 3.2f;
        // Gore slows the lead but doesn't prevent it from firing. Follow
        // the impact with a tackle while it is still within disarm range.
        // Rapture gives the Reaper enough time to attempt a tackle.
        // The long knockdown can protect the whole claw sequence.
        var control = gored || pair && heavyTackler && gap <= 2.3f ||
                      acider && screened && gap <= reach + 0.4f ||
            reaping && !supportOpen && enemy > weapon.Damage.GetTotal().Float() * 3 ||
            kit is { Stance: CasteStance.DefendWeeds, Opener: null } ||
            canRapture && kit!.SequenceTarget == null &&
            !slowedByRapture && ReadyAction(uid, "ActionXenoRapture") == null ||
            // A screened tackle can buy several claws. In the open,
            // harvest on the first hit to unlock an immediate injection.
            alchemist && pair && gap <= 2.3f && !supportOpen && brain.IncomingHits.Count > 0 ||
            alchemist && (screened || fraction >= 0.65f && survival > 2.5f) &&
            ReadyAction(uid, "ActionXenoTailInjection") == null ||
            kit is { Stance: CasteStance.Skirmish, PressMelee: false, Preparation: not null } &&
            now < kit.NextPreparation && availableRange < gap ||
            kit is { Stance: CasteStance.Artillery or CasteStance.FireAndMove, PressMelee: false } &&
            gap <= reach + (hedgehog || toxic ? 0 : 0.65f) &&
            availableRange <= (hedgehog || toxic ? reach : 2.3f) && kit.SequenceTarget == null && !canLeap ||
            heatshield && kit?.SequenceTarget == null && availableRange == 0 ||
            lightSkirmisher && !canLeap && availableRange == 0;
        // Don't spend a short opening on the Lesser Drone's four or
        // five disarms. Land the first hit before the second lane opens.
        // A builder with enough time for the disarm can keep one marine
        // out of the fight for most of the remaining claw sequence.
        var longPin = supportBuilder && fraction >= 0.6f && enemy > hit * 4 &&
            TryComp<TackleComponent>(uid, out var pinning) && pinning.Min <= 2 &&
            (pinning.StunMin >= TimeSpan.FromSeconds(5) ||
             // The first disarm is available on contact. Budget one
             // cooldown for each further attempt before the pin starts.
             resinWalker && pinning.StunMin.TotalSeconds > (pinning.Max - 1) * hit / meleeDps &&
             clawTime + (pinning.Max - 1) * hit / meleeDps < survival);
        var exposedBuilder = supportBuilder && crossfire && !longPin && brain.TackleTarget == null &&
                             brain.IncomingHits.Count > 0 && TackleProgress(uid, target, now) == 0;
        // The Acider's four or five disarms cost almost a whole pass.
        // Keep applying its claw effect while the covering marine can fire.
        var acidPass = acider && crossfire && brain.TackleTarget == null && clawTime < survival;
        if ((fragileBuilder || exposedBuilder || acidPass) && pair && clear &&
            (gap < 3.5f || screened && fraction > 0.65f) &&
            _steering.CanMoveStraightTo(uid, threat))
        {
            if (brain.EscapePoint != null || brain.Decision != RunnerDecision.Pressing)
                StartAttackManeuver(uid, brain, RunnerDecision.Pressing);
            brain.PlanReason = "Cut across the lead marine between swipes";
            brain.Exchange = ExchangeDecision.Continue;
            brain.TookHit = false;
            brain.NextThink = now + _time.TickPeriod * 2;
            if (swing <= 0)
            {
                if (gap <= reach)
                    Slash(uid, brain, target, weaponId, weapon);
                else if (gap <= 2.3f && (fragileBuilder || velocity.LengthSquared() > 1))
                    TryCasteAction(uid, brain, target, "ActionXenoTailStab");
            }
            if (_mob.IsAlive(target))
                PositionForContact(uid, brain, target, velocity, reach, 0, now, true);
            return true;
        }
        var shortPass = fragileBuilder && !brain.BrokePair && clear && !supportOpen &&
                        brain.FightingCorner != null && gap <= 4.25f &&
                        clawTime <= 0.8f && contact < 0.5f && contact < survival;
        if (shortPass)
            brain.ClosePassUntil = now + TimeSpan.FromSeconds(0.85);
        var useControl = !shortPass && !(builder && health < 300 && pair && !HasComp<StunnedComponent>(target));
        if (clear && useControl && !toxicPass && !followSpread && !followAcid && !afterSpray &&
            (control || brain.TackleTarget == target) && (pair || brain.BrokePair) &&
            TryIsolate(uid, brain, target, velocity, gap, reach, now, enemy, hit, fraction, supportOpen))
            return true;
        var reserve = crossfire ? 1.35f : pair ? 0.42f : 0.18f;
        // A builder already in reach can remove one source of damage on the
        // next swing. Don't reserve a whole extra exchange for that last hit.
        var lastClaw = builder && pair && enemy <= hit && gap <= reach + 0.25f &&
            clawTime <= 1 && remaining > 0;
        var readyToFinish = clear && finish < 1.6f && finish + (lastClaw ? 0.15f : reserve) < survival &&
            (brain.IncomingHits.Count >= 2 || enemy <= hit);
        // Don't discard a two-swipe finish to cross the same open
        // ground twice. Keep checking the budget on every turn.
        if ((lurker || acider) && pair && clear && gap <= reach + 0.6f &&
            brain.LastClaw is {} confirmed && confirmed.Target == target &&
            now - confirmed.Time < TimeSpan.FromSeconds(1.4) && enemy <= hit * 2 &&
            fraction > 0.25f && clawTime + (enemy > hit ? hit / meleeDps : 0) + 0.25f < survival)
            readyToFinish = true;
        var inContact = clear && (gap <= reach || availableRange >= gap || canLeap);
        var chase = brain.PursuitUntil > now;
        var successfulPass = measured > 0 || brain.PassHits > 0;
        var committed = previous is ExchangeDecision.Continue or ExchangeDecision.Finish;
        // A screened approach can reach Rapture before the support
        // marine has room to spread out. Don't turn for a corner first.
        var approachRapture = canRapture && pair && clear && !supportOpen &&
                              gap <= 6.5f && fraction >= 0.75f && ReadyAction(uid, "ActionXenoRapture") != null;
        // A cold Heatshield cannot keep up with a retreating pair.
        // Draw the first pursuer to a bend until ignition or contact.
        var drawIn = heatshield && pair && !_flames.IsOnFire((uid, null)) && gap > reach + 0.5f;
        var press = kit?.PressMelee == true && !drawIn || toxicPass || hedgehog || slowedByRapture ||
                    approachRapture || interceptMine || followSpread || followAcid;
        var canTrade = finish + reserve < survival && brain.IncomingHits.Count >= 2;
        var opening = clear && (canLeap || gap <= reach + 0.5f ||
            screened && clawTime < 0.55f && kit?.Stance != CasteStance.DefendWeeds);
        // A Lesser Drone cannot absorb sustained fire even from one marine.
        // Draw them around a corner until a protected rush can actually connect.
        var screenedRush = kit?.Stance == CasteStance.DefendWeeds && health < 300 && clear &&
            (screened && clawTime < 0.45f || gap <= 2.4f);
        var needsIsolation = !opening && !screenedRush && now >= brain.ClosePassUntil && !press && !ranged && !HasComp<CMULurkerCombatComponent>(uid) &&
            (pair || brain.FightingCorner != null) && !canTrade;
        if (!readyToFinish && !brain.BrokePair && needsIsolation &&
            FightFromCorner(uid, brain, target, threat, clear, gap, reach, swing, availableRange, canLeap, now,
                health < 400))
            return true;
        if (!needsIsolation || readyToFinish) brain.FightingCorner = null;
        var risk = (contact + reserve) / MathF.Max(0.1f, survival);
        var attackValue = (inContact ? 2.2f : 1.2f) + fraction * 2 + (press ? 0.8f : 0) +
            (screened ? 1.25f : 0) + (committed ? 0.45f : 0) + (chase && inContact ? 0.6f : 0)
            - MathF.Min(3, contact) - risk * 2;
        var exitValue = (crossfire ? 1.6f : 0.5f) + (1 - fraction) * 2 +
            (successfulPass && !press ? 0.85f : 0) + (previous == ExchangeDecision.Withdraw ? 0.55f : 0);
        var betweenShots = ranged && availableRange < gap && gap > reach && now < kit!.FiringUntil;
        if (betweenShots && (gap > reach + 0.45f || crossfire))
            exitValue += 5;
        // The surviving marine may already be wounded. Take a short finish, but never
        // budget the next pass from a momentary lull while the second marine changes angle.
        var counter = canLeap || gap <= reach + 0.45f || availableRange >= gap;
        var leavePair = brain.BrokePair && !readyToFinish && !canTrade &&
            fraction < (press ? 0.42f : 0.60f) && enemy > enemyLimit.Value.Float() * 0.35f &&
            !(counter && fraction > 0.3f && contact + 0.45f < survival);
        if (leavePair) exitValue += 5;
        if (brain.BrokePair && !leavePair && !betweenShots && (counter || fraction > 0.60f))
            attackValue += 2;
        if (opening && !leavePair && !betweenShots && (screened || !supportOpen || chase))
            attackValue += 2.4f;
        if (press && !crossfire && (canTrade || fraction > 0.4f))
            attackValue += 2;
        if (screenedRush || slowedByRapture && clawTime < 0.5f && survival > clawTime + 0.55f)
            attackValue += 4;
        if (brain.FightingCorner != null && inContact)
            attackValue += 3;

        var sheltered = !clear && CoverFromThreats(brain, threat, here) == 3;
        if (sheltered && (fraction < 0.48f || leavePair || previous == ExchangeDecision.Withdraw))
        {
            brain.TookHit = false;
            brain.Exchange = ExchangeDecision.Withdraw;
            brain.PlanReason = "Break pursuit behind cover";
            if ((leavePair || fraction < 0.48f || !ranged && !brain.BrokePair) && TryExtendScreenedExit(uid, brain, now)) return true;
            if (brain.Decision != RunnerDecision.HoldingCover)
                StartAttackManeuver(uid, brain, RunnerDecision.HoldingCover);
            if (brain.BrokePair && (leavePair || fraction < 0.48f)) return true;
            if (ranged && kit != null && now < kit.FiringUntil)
            {
                kit.ReloadCover = _xform.GetMoverCoordinates(uid);
                kit.CoverDeadline = kit.FiringUntil;
                brain.Exchange = ExchangeDecision.Assessing;
                return false;
            }
            if (fraction < 0.48f && now - brain.SeenAt < TimeSpan.FromSeconds(2)) return true;
            if (now - brain.SeenAt < TimeSpan.FromSeconds(0.6)) return true;
            brain.Exchange = ExchangeDecision.Assessing;
            brain.UnderPressure = brain.BrokePair;
            brain.ReassessAt = now;
            return false;
        }
        // Don't oscillate between a committed close pass and the same unsheltered exit.
        var closePass = clear && now < brain.ClosePassUntil &&
            (gap <= reach + 1.25f || (alchemist || resinWalker) && !supportOpen && gap <= 2.8f ||
             fragileBuilder && !supportOpen && gap <= 4.25f && contact < survival);
        if (!readyToFinish && !closePass && (leavePair || exitValue > attackValue || survival <= contact + 0.15f ||
            remaining <= health * 0.2f && finish > survival && survival < 1.5f ||
            !clear && crossfire && brain.IncomingDps > 0))
        {
            if (tremorWindow && StrikeDuringTremor(uid, brain, target, velocity, gap, reach, now))
                return true;
            brain.PlanReason = leavePair ? "Disengage from the surviving marine" :
                ranged && availableRange <= 3 ? "Move during cooldown" :
                crossfire ? "Break both firing lanes" : "Leave before the next exchange";
            brain.Exchange = ExchangeDecision.Withdraw;
            brain.TookHit = false;
            brain.CombatPosition = null;
            brain.RegroupUntil = now + TimeSpan.FromSeconds(0.45);
            if (brain.EscapePoint == null || brain.DestinationHasCover && now >= brain.NextPositionReview &&
                CoverFromThreats(brain, threat, _xform.ToMapCoordinates(brain.EscapePoint.Value)) < 3)
            {
                brain.NextPositionReview = now + TimeSpan.FromSeconds(0.35);
                brain.Decision = RunnerDecision.EvadingHit;
                brain.PassHits = 0;
                brain.NeedsNewApproach = true;
                BeginManeuver(uid, brain, target, now);
            }
            // Compare the actual first stretch of the exit against time to contact.
            // A slow melee caste can take more damage running along a hall than crossing a tile.
            var reachableStrike = canLeap || gap <= reach + 1.1f && clawTime < 0.6f;
            if (clear && (pair && !press || brain.BrokePair) && reachableStrike &&
                ExposedExitTime(brain, here, threat, speed) > contact + (brain.BrokePair ? 0.25f : 0.4f))
            {
                brain.ClosePassUntil = now + TimeSpan.FromSeconds(0.85);
                brain.FightingCorner = null;
                closePass = true;
            }
            else
            {
                AttackOnExit(uid, brain, target, clear, now);
                return true;
            }
        }
        if (!clear)
        {
            if (!observed && now - brain.SeenAt > TimeSpan.FromSeconds(2))
                brain.UnderPressure = false;
            return false;
        }
        brain.TookHit = false;
        brain.Exchange = readyToFinish ? ExchangeDecision.Finish : ExchangeDecision.Continue;
        brain.PlanReason = readyToFinish ? "Finish the wounded marine" : shortPass ? "Catch the lead marine at the corner" :
            closePass ? "Strike before crossing the exposed corridor" :
            screened ? "Press while the partner cannot fire" :
            ranged ? "Find a shot across cover" : "Intercept the exposed marine";
        brain.RegroupUntil = default;
        if (!committed || brain.EscapePoint != null)
        {
            StartAttackManeuver(uid, brain, RunnerDecision.Closing);
            brain.NextPositionReview = default;
            brain.CombatPosition = null;
        }
        brain.PassBearing = Bearing(offset);
        if (gap <= reach && swing <= 0 && (readyToFinish || toxicPass || now < kit?.NextAbility ||
            kit?.Stance == CasteStance.DefendWeeds || kit == null && !HasComp<CMULurkerCombatComponent>(uid)))
        {
            Slash(uid, brain, target, weaponId, weapon);
            brain.Decision = RunnerDecision.Pressing;
            brain.NextThink = now + _time.TickPeriod;
        }
        else if (kit != null && UseCasteKit(uid, brain, kit, target, offset, velocity, now))
        {
            if (HasComp<ActiveDoAfterComponent>(uid) || HasComp<XenoLeapingComponent>(uid) ||
                HasComp<XenoDespoilerChargingBarrageComponent>(uid) || brain.Decision == RunnerDecision.FollowingUp)
                return true;
            brain.NextThink = now + _time.TickPeriod;
        }
        else if (TryComp<CMULurkerCombatComponent>(uid, out var hunter) &&
            HandleLurkerContact(uid, hunter, brain, target, offset, velocity, true, now)) return true;
        else if (canLeap && Launch(uid, brain, target, offset, false)) return true;
        else if (kit == null && TryRunnerStrike(uid, brain, target, gap))
        {
            brain.Decision = RunnerDecision.UsingCasteAbility;
            brain.NextThink = now + _time.TickPeriod;
        }
        else if (gap <= reach)
        {
            brain.Decision = RunnerDecision.Pressing;
            if (swing <= 0) Slash(uid, brain, target, weaponId, weapon);
        }
        else
            brain.Decision = RunnerDecision.ClosingToStrike;

        // Wake up when claws come ready or the moving target enters reach, even between decisions.
        if (clawTime > 0 && clawTime < 0.15f && now + TimeSpan.FromSeconds(clawTime) < brain.NextThink)
            brain.NextThink = now + TimeSpan.FromSeconds(clawTime);
        // A ranged caste that committed to a claw pass needs a contact
        // point, even if it entered the pass with a distant firing position.
        var closeForClaws = closePass || followSpread || followAcid || afterSpray || readyToFinish && availableRange < gap;
        if (!TerminatingOrDeleted(target) && _mob.IsAlive(target))
            PositionForContact(uid, brain, target, velocity, reach, ranged && !closeForClaws ? kit!.FiringDistance : 0, now,
                (pair || brain.BrokePair) && (!press || crossfire || brain.BrokePair || fraction < 0.6f));
        return true;
    }

    private bool TryRunnerStrike(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target, float distance)
    {
        if (!IsRunner(uid))
            return false;
        return distance <= 2.3f && TryCasteAction(uid, brain, target, "ActionXenoTailStab") ||
            distance <= 7 && TryCasteAction(uid, brain, target, "ActionXenoBoneChips");
    }
}
