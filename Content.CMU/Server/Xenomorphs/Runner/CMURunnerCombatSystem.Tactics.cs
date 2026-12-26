using System.Numerics;
using Content.Server.CMU14.Threats.Mobs.Xeno.Gambler;
using Content.Server.NPC.Components;
using Content.Server.Hands.Systems;
using Content.Shared._RMC14.Xenonids.Parasite;
using Content.Shared._RMC14.Xenonids.Projectile.Parasite;
using Content.Shared._RMC14.Xenonids.Alchemist;
using Content.Shared._RMC14.Xenonids.Construction.DeployedTraps;
using Content.Shared._RMC14.Xenonids.Dancer;
using Content.Shared._RMC14.Xenonids.Finesse;
using Content.Shared._RMC14.Xenonids.Heatshield;
using Content.Shared.CMU14.Threats.Mobs.Xeno.Caste.Bull;
using Content.Shared._RMC14.Xenonids.Rage;
using Content.Shared._RMC14.Slow;
using Content.Shared.Stunnable;
using Content.Shared._RMC14.Xenonids.Sentinel;
using Content.Shared._RMC14.Xenonids.Walker;
using Content.Shared._RMC14.Xenonids.Weeds;
using Content.Shared.Movement.Components;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private HandsSystem _casteHands = default!;
    [Dependency] private SharedXenoWeedsSystem _weeds = default!;
    [Dependency] private XenoRageSystem _rage = default!;

    private static readonly TimeSpan MineDelay = TimeSpan.FromSeconds(1.35);

    // A snared marine takes delayed damage even after line of sight breaks.
    // Leave time to get around the corner while the mine is still arming.
    private bool BreakAfterSpread(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, TimeSpan now, float remaining, bool clear)
    {
        // A regular blast deals about 65 damage to a marine in the review.
        if (kit.MineTarget != target || now >= kit.BlastAt + _time.TickPeriod || remaining > 65 ||
            !TryComp<XenoCaughtInTrapComponent>(target, out var snare) || snare.ExpireTime < kit.BlastAt)
            return false;

        WithdrawBeforeImpact(uid, brain, target, now, clear, "Break contact before the acid mine detonates");
        return true;
    }

    private void WithdrawBeforeImpact(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        TimeSpan now, bool clear, string reason)
    {
        brain.Exchange = ExchangeDecision.Withdraw;
        brain.NextThink = now + _time.TickPeriod * 2;
        brain.RegroupUntil = now + TimeSpan.FromSeconds(0.45);
        brain.ClosePassUntil = default;
        brain.TookHit = false;
        brain.CombatPosition = null;
        if (brain.EscapePoint == null)
        {
            brain.Decision = RunnerDecision.EvadingHit;
            BeginManeuver(uid, brain, target, now);
        }
        brain.PlanReason = reason;
        AttackOnExit(uid, brain, target, clear, now);
    }

    private void MinePursuit(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        Vector2 velocity, float gap)
    {
        var snareReady = ReadyAction(uid, "ActionXenoDeployTraps") != null;
        if (!snareReady && ReadyAction(uid, "ActionXenoAcidMine") == null)
            return;

        var here = _xform.GetMapCoordinates(uid);
        var there = _xform.GetMapCoordinates(target);
        var toward = Bearing(here.Position - there.Position);
        var closing = Vector2.Dot(velocity, toward);
        if (snareReady)
        {
            // Place the second snare on the route towards the last
            // sighting. Keep a charge while the survivor is backing away.
            if (gap > 2 && closing < 0.5f)
                return;
            var crossing = there.Offset(toward * Math.Clamp(gap - 1, 0, 1.5f));
            var trap = _xform.ToCoordinates(_xform.GetMoverCoordinates(target).EntityId, crossing);
            TryCasteAction(uid, brain, target, "ActionXenoDeployTraps", trap);
            return;
        }
        if (gap > 4 && closing < 0.5f)
            return;

        // Aim ahead of a pursuing survivor. For a close turn, cover the
        // space we are leaving instead of aiming past the next corner.
        var lead = velocity * (float)MineDelay.TotalSeconds;
        if (lead.Length() > 4f)
            lead = Bearing(lead) * 4f;
        if (Vector2.Dot(lead, toward) > gap)
            lead = here.Position - there.Position;
        var point = there.Offset(lead);
        if (!_interaction.InRangeUnobstructed(there, point, 5f, predicate: e => e == uid || e == target))
            point = there;
        var aim = _xform.ToCoordinates(_xform.GetMoverCoordinates(target).EntityId, point);
        TryCasteAction(uid, brain, target, "ActionXenoAcidMine", aim);
    }

    // A freshly caught marine is held for 1.75 seconds, so even the usual follow-up delay matters.
    private void ExploitTrap(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit, EntityUid target,
        bool clear, TimeSpan now, Vector2 velocity)
    {
        if (ReadyAction(uid, "ActionXenoAcidMine") == null)
            return;

        bool Caught(EntityUid marine) =>
            TryComp<XenoCaughtInTrapComponent>(marine, out var trap) &&
            trap.ExpireTime >= now + MineDelay;

        // Don't redirect the claw pass just to hit the caught partner.
        EntityUid victim;
        EntityCoordinates? crossing = null;
        if (clear && Caught(target))
            victim = target;
        else if (brain.SupportingMarine is {} partner && Caught(partner) &&
                 _interaction.InRangeUnobstructed(uid, partner, 10))
            victim = partner;
        else if (clear && HasComp<StunnedComponent>(target) &&
                 brain.TackleTarget == target && _interaction.InRangeUnobstructed(uid, target, 2.3f))
            victim = target;
        else if (clear && brain.SupportingMarine != null && kit.SequenceTarget == target && now < kit.SequenceUntil &&
                 kit.SnarePoint is {} snare && snare.IsValid(EntityManager) && velocity.LengthSquared() > 1)
        {
            // Start the delay during the approach only when the observed
            // movement will cross the snare before the mine activates.
            var toTrap = _xform.ToMapCoordinates(snare).Position - _xform.GetWorldPosition(target);
            var arrival = Vector2.Dot(toTrap, velocity) / velocity.LengthSquared();
            if (arrival < 0 || arrival >= MineDelay.TotalSeconds || (toTrap - velocity * arrival).LengthSquared() > 0.64f)
                return;
            crossing = snare;
            victim = target;
        }
        else
            return;

        if (TryCasteAction(uid, brain, victim, "ActionXenoAcidMine", crossing))
        {
            kit.MineTarget = victim;
            kit.BlastAt = now + MineDelay;
            kit.HoldUntil = now + TimeSpan.FromSeconds(4);
        }
    }

    // The Gambler receives a different hand after every spin. Use only
    // unspent grants. Native targeting, costs and removal still apply.
    private bool TryGamblerReward(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, float gap, float reach, bool partnerOpen, TimeSpan now)
    {
        if (now < kit.NextAbility || !TryComp<CMUXenoGambleStateComponent>(uid, out var state) ||
            state.Grants.Count == 0)
            return false;

        var held = HasComp<StunnedComponent>(target);
        var close = gap <= reach;
        var threatened = partnerOpen || !held && brain.IncomingDps > 0;
        var best = 0;
        string? choice = null;
        var victim = target;
        foreach (var grant in state.Grants)
        {
            if (grant.Used || TerminatingOrDeleted(grant.Action) ||
                MetaData(grant.Action).EntityPrototype?.ID is not {} id)
                continue;

            var recipient = target;
            var priority = id switch
            {
                "ActionXenoDefensiveShield" or "ActionXenoReflectiveShield" or
                    "ActionXenoBulwarkOfTheHive" or "ActionXenoSoak" or "ActionXenoCrusherSoak"
                    when threatened => 6,
                "ActionXenoScreech" or "ActionXenoTremor" when threatened && gap <= 3 => 5,
                "ActionXenoStomp" or "ActionXenoTailSweep" when !held && close => 5,
                "ActionXenoToxicSlash" or "ActionXenoParalyzingSlash" when close => 4,
                "ActionXenoCripplingStrike" when close && brain.LastClaw is {} last &&
                    last.Target == target && now - last.Time < TimeSpan.FromSeconds(0.6) => 4,
                "ActionXenoAcidShotgun" or "ActionXenoScatteredSpit" when gap <= 2.4f => 4,
                "ActionXenoAcidMine" when held && gap <= 3 => 4,
                "ActionXenoLunge" or "ActionXenoTailTrip" when !held && !close && gap <= 4 => 4,
                "ActionXenoPunch" or "ActionXenoRend" or "ActionXenoTailJab" when close => 3,
                "ActionXenoVenatorCorrosiveSpit" or "ActionXenoSpit" or "ActionXenoSpitPraetorian" or
                    "ActionXenoVenatorAcidBlob" or "ActionXenoSlowingSpit" or "ActionXenoToxicSpit" or
                    "ActionXenoBoneChips" when gap <= 6 => 3,
                "ActionXenoSprayAcid" or "ActionXenoSprayAcidBoiler" or
                    "ActionXenoSprayAcidPraetorian" when gap <= 5 => 2,
                _ => 0,
            };
            // Displace the partner, never knock the focus out of claw range.
            if (id is "ActionXenoFling" or "ActionXenoClothesline" or "ActionXenoHeadbutt" &&
                partnerOpen && brain.SupportingMarine is {} partner &&
                _interaction.InRangeUnobstructed(uid, partner, 1.5f))
            {
                recipient = partner;
                priority = 5;
            }
            if (priority <= best || !UsefulAttack(uid, recipient, id) || ReadyAction(uid, id) == null)
                continue;
            best = priority;
            choice = id;
            victim = recipient;
        }
        if (choice == null || !TryCasteAction(uid, brain, victim, choice))
            return false;

        kit.NextAbility = now + TimeSpan.FromSeconds(0.35);
        brain.NextThink = now + _time.TickPeriod;
        return true;
    }

    private bool UsefulInPair(EntityUid uid, EntityUid target, string action, CMURunnerCombatComponent brain)
    {
        switch (action)
        {
            case "CMUActionXenoPsychicCrush":
                // After dropping the lead, don't stand through a full channel
                // while the partner is already landing shots.
                return !brain.BrokePair || brain.IncomingDps == 0 || HasComp<StunnedComponent>(target);
            case "ActionXenoVenatorCorrosiveSpit":
                // A moving cast can run before the queued follow-up.
                // Don't spend the shared cooldown recoating the target.
                return !HasComp<Content.Shared._RMC14.Xenonids.Projectile.Spit.Charge.UserAcidedComponent>(target) ||
                       !TryComp<CMUCasteCombatComponent>(uid, out var venom) ||
                       venom.FollowUp is not {} blob || !venom.Attacks.TryGetValue(blob, out var range) ||
                       !_xform.GetMapCoordinates(uid).InRange(_xform.GetMapCoordinates(target), range) ||
                       ReadyAction(uid, blob) == null;
            // These tails share the disarm cooldown. A surviving partner
            // can fire through the whole extra swing. Save the tail for
            // a knockdown unless we're already leaving or finishing.
            case "ActionXenoTailSlam" when HasComp<XenoHeatshieldComponent>(uid):
            case "ActionXenoTailStab" when HasComp<CMUXenoBullChargeComponent>(uid):
            case "ActionXenoTailStab" when TryComp<CMUCasteCombatComponent>(uid, out var kit) &&
                                                  (kit.Preparation == null || kit.HomeAction?.Id == "ActionXenoResinWalker") &&
                                                  FollowThroughTackle(kit):
                return brain.SupportingMarine == null || HasComp<StunnedComponent>(target) ||
                       brain.Exchange is ExchangeDecision.Finish or ExchangeDecision.Withdraw;
            case "ActionXenoVomitBile":
                // Unlit bile only adds stacks. Save it for the burning spray.
                return brain.SupportingMarine == null || _flames.IsOnFire((uid, null));
            case "ActionXenoAcidBall":
                // A stationary channel gives both pursuers time to fire.
                // Use the mobile spray and spit while the partner has sight.
                return brain.SupportingMarine == null && brain.IncomingDps == 0 ||
                    HeldThrough(target, _time.CurTime + TimeSpan.FromSeconds(1.5)) &&
                    (brain.SupportingMarine == null || CoverAt(brain.SupportPosition, _xform.GetMapCoordinates(uid)) == 3);
            case "ActionXenoAcidShotgun":
                // Mine the first snare at range. Keep the wide spread for
                // the pursuer rounding the corner, where more pellets land.
                return _interaction.InRangeUnobstructed(uid, target, 1.85f);
            case "ActionXenoReaperRedGas":
                // Each row channels in place. Keep the resin for Carrion Mantle
                // while the pair can still close on us.
                return brain.SupportingMarine == null && HasComp<StunnedComponent>(target);
            case "ActionXenoFireSpikes":
            case "ActionXenoSpikeShed":
                return CanSpendShards(uid, action);
            case "ActionXenoTailInjection":
                return TryComp<XenoAlchemistComponent>(uid, out var stock) &&
                       stock.Sagunine + stock.Cholinine + stock.Noctine > 0;
            case "ActionXenoDrainSting":
                // Consume stacks after the coated hits. A low-health Sentinel
                // can cash them in earlier if it needs the heal immediately.
                return !HasComp<XenoActiveToxicSlashComponent>(uid) ||
                       TryComp<XenoIntoxicatedComponent>(target, out var poison) && poison.Stacks >= poison.HighStackThreshold ||
                       brain.IncomingDps > 0 && brain.SurvivalSeconds < 0.8f;
            // A low-rage sweep roots the caster for up to two seconds for less
            // damage than one claw. Claw hits heal and build the next rage level.
            case "ActionXenoEviscerate":
                var rage = _rage.GetRage(uid);
                if (rage < 4 || brain.Exchange == ExchangeDecision.Finish) return false;
                if (brain.IncomingDps > 0 && brain.SurvivalSeconds < (rage == 4 ? 1.6f : 1.2f)) return false;
                return rage >= 5 || brain.SupportingMarine is {} partner &&
                    _interaction.InRangeUnobstructed(uid, partner, 2.5f);
            case "ActionXenoClothesline":
                // Save the displacement for the second marine or the enhanced heal.
                return target != brain.Target || brain.Exchange == ExchangeDecision.Withdraw ||
                       _rage.GetRage(uid) >= 3 && _damage.GetTotalDamage(uid) >= 180;
            case "ActionXenoTailStab" when HasComp<XenoRageComponent>(uid):
                return !_interaction.InRangeUnobstructed(uid, target, 1.5f);

            // Oppressor's Dislocate roots a debuffed marine. On an unaffected
            // marine it throws the target out of reach instead.
            case "ActionXenoDislocate":
                return HasComp<RMCSlowdownComponent>(target) || HasComp<RMCSuperSlowdownComponent>(target) ||
                       HasComp<RMCRootedComponent>(target) || HasComp<StunnedComponent>(target) ||
                       brain.Exchange == ExchangeDecision.Finish;
            case "ActionXenoAbduct":
                return brain.SupportingMarine == null && !_interaction.InRangeUnobstructed(uid, target, 2.3f);
            case "ActionXenoTailLash":
                return target != brain.Target || brain.Exchange == ExchangeDecision.Withdraw ||
                       !_interaction.InRangeUnobstructed(uid, target, 1.6f);
            default:
                return true;
        }
    }

    private bool UsefulAttack(EntityUid uid, EntityUid target, string action)
    {
        if (TryComp<CMURunnerCombatComponent>(uid, out var brain) &&
            (brain.SupportingMarine != null || brain.BrokePair) && !UsefulInPair(uid, target, action, brain))
            return false;
        return action switch
        {
            // Avoid a long bombardment at close range or throwing the focus target
            // out of claw reach in the middle of a pass.
            "ActionXenoBombard" => !TryComp<CMURunnerCombatComponent>(uid, out var artillery) ||
                !artillery.UnderPressure || !_xform.GetMapCoordinates(uid).InRange(_xform.GetMapCoordinates(target), 7),
            "ActionXenoFling" => !TryComp<CMURunnerCombatComponent>(uid, out var brawler) ||
                !brawler.UnderPressure || brawler.Exchange == ExchangeDecision.Withdraw ||
                target != brawler.Target,
            "ActionXenoDrainSting" => TryComp<XenoIntoxicatedComponent>(target, out var toxin) &&
                (toxin.Stacks >= toxin.HighStackThreshold || toxin.Stacks >= 5 && _damage.GetTotalDamage(uid) > 0),
            "ActionXenoImpale" => HasComp<XenoMarkedComponent>(target) || HasComp<XenoYellowMarkedComponent>(target),
            "ActionXenoThrowParasite" => TryComp<XenoParasiteThrowerComponent>(uid, out var carrier) &&
                (carrier.CurParasites > 0 || _casteHands.GetActiveItem((uid, null)) is {} held && HasComp<XenoParasiteComponent>(held)),
            _ => true,
        };
    }

    // Resin Walker is a toggle with continuous plasma upkeep. Keep it
    // independent of the melee cooldown and only undo our own activation.
    private void UpdateResinWalker(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        bool movingOnWeeds, TimeSpan now)
    {
        const string action = "ActionXenoResinWalker";
        if (!TryComp<XenoResinWalkerComponent>(uid, out var walker))
        {
            kit.StartedResinWalker = false;
            return;
        }
        // Plasma upkeep can switch the effect off independently of the action icon.
        if (!walker.Active)
            kit.StartedResinWalker = false;
        if (movingOnWeeds == walker.Active || !movingOnWeeds && !kit.StartedResinWalker)
            return;

        if (TryCasteAction(uid, brain, uid, action))
        {
            kit.NextHomeAction = now + TimeSpan.FromSeconds(0.6);
            kit.StartedResinWalker = walker.Active;
        }
    }

    private bool TryCasteSequence(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid target, float distance, float closingSpeed, TimeSpan now)
    {
        if (brain.Exchange == ExchangeDecision.Finish) return false;
        if (kit.SequenceTarget == target && now < kit.SequenceUntil && kit.FollowUp is {} finish &&
            kit.Attacks.TryGetValue(finish, out var range) && UsefulAttack(uid, target, finish) &&
            (finish.Id != "ActionXenoAcidShotgun" || HasComp<XenoCaughtInTrapComponent>(target)) && ReadyAction(uid, finish) != null)
        {
            if (distance <= range && now >= kit.NextAbility && TryCasteAction(uid, brain, target, finish))
            {
                kit.SequenceTarget = null;
                StartAttackManeuver(uid, brain, RunnerDecision.UsingCasteAbility);
                kit.NextAbility = now + TimeSpan.FromSeconds(0.35);
                return true;
            }
            if (distance <= range && now < kit.NextAbility)
            {
                if (brain.UnderPressure)
                {
                    // Preserve the queued follow-up while the contact planner keeps moving.
                    brain.NextThink = kit.NextAbility < brain.NextThink ? kit.NextAbility : brain.NextThink;
                    return false;
                }
                StartAttackManeuver(uid, brain, RunnerDecision.FollowingUp);
                return true;
            }
            var step = distance - range + 0.15f;
            var speed = Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed;
            var advance = _xform.GetMapCoordinates(uid).Offset(Bearing(_xform.GetWorldPosition(target) - _xform.GetWorldPosition(uid)) * step);
            if (distance > range && step < speed * (kit.SequenceUntil - now).TotalSeconds && _steering.CanMoveStraightTo(uid, advance))
            {
                if (brain.Decision != RunnerDecision.FollowingUp)
                    StartAttackManeuver(uid, brain, RunnerDecision.FollowingUp);
                Move(uid, new EntityCoordinates(target, Vector2.Zero), MathF.Max(0.25f, range - 0.18f));
                return true;
            }
        }

        if (now < kit.NextAbility) return false;
        if (kit.Preparation is {} prep && now >= kit.NextPreparation &&
            // An Alchemist can harvest chemicals with its claws. Producing
            // them in the open gives both pursuers two seconds of free hits.
            !(prep.Id == "ActionXenoProduceChemical" && (brain.SupportingMarine != null || brain.BrokePair)) &&
            (distance >= (brain.SupportingMarine != null && kit.Stance == CasteStance.DefendWeeds ? 6f : 2.3f) ||
             brain.UnderPressure && prep.Id is "ActionXenoSoak" or "ActionXenoSpikeShield"))
        {
            kit.NextPreparation = now + TimeSpan.FromSeconds(1);
            var prepare = prep.Id switch
            {
                "ActionXenoPlantWeeds" or "ActionXenoPlantWeedsHardy" or "ActionLesserDronePlantWeeds" => !_weeds.IsOnWeeds(uid),
                "ActionXenoToggleCrest" => brain.IncomingDps > 0 || closingSpeed > 0.7f,
                // Encasing before the bash loses the approach and its immediate tail follow-up.
                "ActionXenoEncasedPlates" => brain.IncomingDps > 0,
                "ActionXenoSoak" or "ActionXenoSpikeShield" =>
                    brain.IncomingDps > 0 || brain.SupportingMarine != null && distance < 7,
                "ActionXenoProduceChemical" => TryComp<XenoAlchemistComponent>(uid, out var alchemist) &&
                    alchemist.Sagunine + alchemist.Cholinine + alchemist.Noctine == 0,
                _ => true,
            };
            if (prepare && ReadyAction(uid, prep) is {} available && !available.Comp.Toggled && TryCasteAction(uid, brain, uid, prep))
            {
                StartAttackManeuver(uid, brain, RunnerDecision.Preparing);
                if (kit.Stance == CasteStance.DefendWeeds && _weeds.IsOnWeeds(uid))
                    kit.WeedAnchor = _xform.GetMoverCoordinates(uid);
                kit.NextPreparation = now + TimeSpan.FromSeconds(8);
                kit.NextAbility = now + TimeSpan.FromSeconds(0.25);
                return true;
            }
        }
        if (kit.HomeAction is {} home && now >= kit.NextHomeAction && distance > 2.8f &&
            !(home.Id == "ActionXenoResinWalker" && (brain.SupportingMarine != null || brain.BrokePair)) &&
            _weeds.IsOnWeeds(uid))
        {
            kit.NextHomeAction = now + TimeSpan.FromSeconds(2);
            if (ReadyAction(uid, home) is {} action && !action.Comp.Toggled && TryCasteAction(uid, brain, uid, home))
            {
                if (home.Id == "ActionXenoResinWalker")
                    kit.StartedResinWalker = true;
                StartAttackManeuver(uid, brain, RunnerDecision.Preparing);
                kit.NextHomeAction = now + TimeSpan.FromSeconds(15);
                kit.NextAbility = now + TimeSpan.FromSeconds(0.3);
                return true;
            }
        }
        if (kit.Opener is not {} opening || kit.FollowUp is not {} follow ||
            !kit.Attacks.TryGetValue(opening, out var openingRange) || distance > openingRange ||
            ReadyAction(uid, follow) == null || !UsefulAttack(uid, target, opening) ||
            !TryCasteAction(uid, brain, target, opening))
            return false;

        kit.SequenceTarget = target;
        kit.SequenceUntil = now + TimeSpan.FromSeconds(2.2);
        kit.NextAbility = now + TimeSpan.FromSeconds(0.3);
        StartAttackManeuver(uid, brain, RunnerDecision.UsingCasteAbility);
        if (kit.FiringDistance > 0)
            kit.FiringUntil = now + TimeSpan.FromSeconds(2.5);
        return true;
    }

    private bool HoldCastePosition(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCombatComponent kit,
        EntityUid marine, Vector2 offset, Vector2 velocity, TimeSpan now)
    {
        if (brain.Exchange == ExchangeDecision.Finish || brain.EscapePoint != null) return false;
        var gap = offset.Length();
        if (kit.Stance == CasteStance.DefendWeeds)
        {
            var here = _xform.GetMoverCoordinates(uid);
            if (_weeds.IsOnWeeds(uid) && (kit.WeedAnchor == null || kit.WeedAnchor.Value.EntityId != here.EntityId))
                kit.WeedAnchor = here;
            if (kit.WeedAnchor is {} anchor && anchor.EntityId == here.EntityId && _weeds.GetWeedsOnFloor(anchor) != null &&
                (brain.PassHits > 0 || brain.IncomingDps > 0 || brain.Decision == RunnerDecision.DefendingWeeds) && gap > 1.8f && Vector2.DistanceSquared(here.Position, anchor.Position) > 1.44f)
            {
                if (brain.Decision != RunnerDecision.DefendingWeeds)
                {
                    StartAttackManeuver(uid, brain, RunnerDecision.DefendingWeeds);
                    brain.PassHits = 0;
                    kit.HoldUntil = now + TimeSpan.FromSeconds(1.3);
                }
                if (now < kit.HoldUntil)
                {
                    Move(uid, anchor, 0.65f);
                    return true;
                }
            }
        }
        if (kit.Stance == CasteStance.Guard && gap is > 1.6f and < 3.8f && Vector2.Dot(velocity, Bearing(offset)) > 1.1f)
        {
            StartAttackManeuver(uid, brain, RunnerDecision.Bracing);
            return true;
        }
        if (kit.Stance == CasteStance.Charge && gap > 2.4f && velocity.LengthSquared() > 1)
        {
            var lead = _xform.GetMapCoordinates(marine).Offset(velocity * Math.Clamp(gap / 18, 0.1f, 0.35f));
            if (_steering.CanMoveStraightTo(uid, lead))
            {
                ClearManeuver(brain);
                brain.Decision = RunnerDecision.ClosingToStrike;
                Move(uid, _xform.ToCoordinates(_xform.GetMoverCoordinates(uid).EntityId, lead), 0.45f);
                return true;
            }
        }
        return false;
    }
}
