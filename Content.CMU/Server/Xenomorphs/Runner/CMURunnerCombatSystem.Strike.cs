using System.Numerics;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared.DoAfter;
using Content.Shared.Mobs;
using Content.Shared.Stunnable;
using Robust.Shared.Map;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    private int EstimateOpposition(EntityUid uid, CMURunnerCombatComponent brain, TimeSpan now)
    {
        var contacts = new HashSet<EntityUid>();
        foreach (var (source, hits) in brain.IncomingByMarine)
            if (hits.Count > 0 && now - hits[^1].Time < TimeSpan.FromSeconds(2))
                contacts.Add(source);
        foreach (var marine in _lookup.GetEntitiesInRange<MarineComponent>(_xform.GetMapCoordinates(uid), 10))
        {
            if (CanHunt(uid, marine.Owner) && _mob.IsAlive(marine.Owner) &&
                _interaction.InRangeUnobstructed(uid, marine.Owner, 10))
                contacts.Add(marine.Owner);
        }
        return contacts.Count;
    }

    private static void EndStrike(CMUCasteCoordinationComponent a)
    {
        if (a.Strike is {} strike) strike.Broken = true;
        a.Strike = null;
    }

    // Forward weed sources are separate entities. Fighters resting within the
    // same accessible pocket can still rally while retaining their own exits.
    private bool SharedRally(EntityUid? first, EntityUid? second)
    {
        if (first == second) return true;
        if (first is not {} a || second is not {} b || TerminatingOrDeleted(a) ||
            TerminatingOrDeleted(b) || !_coordinationHive.FromSameHive(a, b)) return false;
        var left = _xform.GetMoverCoordinates(a);
        var right = _xform.GetMoverCoordinates(b);
        return left.EntityId == right.EntityId && Vector2.DistanceSquared(left.Position, right.Position) <= 49 &&
               !HasBallisticCover(_xform.ToMapCoordinates(left), _xform.ToMapCoordinates(right));
    }

    private bool AvailableFighter(EntityUid uid, CMUCasteCoordinationComponent mate, EntityUid? nest)
        => !mate.Builder && !mate.BatteryDuty && mate.AbortUntil <= _time.CurTime && mate.Guarding == null &&
           SharedRally(mate.Nest, nest) && _mob.IsAlive(uid) && !HasComp<ActorComponent>(uid) &&
           !HasComp<StunnedComponent>(uid) && !HasComp<ActiveDoAfterComponent>(uid);

    private bool Rally(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates home, TimeSpan now)
    {
        if (!a.ReadyAtNest)
        {
            Stop(uid, brain);
            a.ReadyAtNest = true;
            brain.Decision = RunnerDecision.WaitingForBackup;
            brain.PlanReason = "Check the other attackers before leaving cover";
            a.NextRally = now;
        }
        if (now < a.NextRally || !AvailableFighter(uid, a, a.Nest)) return true;
        a.NextRally = now + TimeSpan.FromSeconds(0.25);
        // Keep the shooter out of the assault it is screening. It can
        // still rest, defend the nest and engage a close breach.
        if (now < a.WaitingForMeleeUntil)
        {
            brain.PlanReason = "Hold gas until a melee attacker and wing can push";
            return true;
        }
        if (IsArtillery(uid) && WoundFraction(uid) > 0.12f ||
            a.Salvo is {} activeSalvo && now - activeSalvo.Started < TimeSpan.FromSeconds(11))
        {
            brain.PlanReason = "Guard the exit behind the gas push";
            return true;
        }
        var best = float.NegativeInfinity;
        EntityUid? partner = null;
        var recovering = 0;
        var danger = a.KnownOpposition;
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(uid), 9))
        {
            var id = ally.Owner;
            var mate = ally.Comp;
            if (id == uid || now < mate.WaitingForMeleeUntil || !AvailableFighter(id, mate, a.Nest) || !_coordinationHive.FromSameHive(uid, id) ||
                !mate.Withdrawing || mate.Strike != null ||
                mate.Salvo is {} firing && now - firing.Started < TimeSpan.FromSeconds(11)) continue;
            danger = Math.Max(danger, mate.KnownOpposition);
            recovering++;
            var at = _xform.GetMoverCoordinates(id);
            if (IsArtillery(id) && WoundFraction(id) > 0.12f ||
                !mate.ReadyAtNest || at.EntityId != home.EntityId ||
                Vector2.DistanceSquared(at.Position, _xform.GetMoverCoordinates(uid).Position) > 36 ||
                HasComp<XenoRestingComponent>(id) || !_weeds.IsOnFriendlyWeeds(id) ||
                !TryComp<CMURunnerCombatComponent>(id, out var other) || other.TookHit ||
                !_thresholds.TryGetIncapThreshold(id, out var threshold) ||
                !CanRotate(id, mate, _damage.GetTotalDamage(id).Float() / threshold.Value.Float(), now)) continue;
            var split = IsFrontliner(id) && IsFrontliner(uid) && danger >= 2;
            // Keep the artillery piece off the front while its glob is
            // recharging if another combat partner is ready.
            var reserveGun = TryComp<CMUCasteCombatComponent>(id, out var gun) && gun.Opener?.Id == "ActionXenoBombard";
            var score = (reserveGun ? -4 : 0) + (split ? 5 : IsBackliner(id) != IsBackliner(uid) ? 3 : 0) - Vector2.Distance(at.Position, home.Position)
                        - 6 * _damage.GetTotalDamage(id).Float() / threshold.Value.Float();
            if (score <= best) continue;
            best = score;
            partner = id;
        }

        if (partner is not {} buddy)
        {
            if (LaunchSortie(uid, brain, a, home, now)) return true;
            if (danger < 2 && recovering == 0 && _thresholds.TryGetIncapThreshold(uid, out var own) &&
                _damage.GetTotalDamage(uid).Float() <= own.Value.Float() * 0.09f) return false;
            brain.PlanReason = recovering > 0
                ? $"Wait for a partner. {danger} recent contacts, {recovering} recovering"
                : $"Guard the node. {danger} recent contacts and no ready attacker";
            return true;
        }

        var second = Comp<CMUCasteCoordinationComponent>(buddy);
        var lead = IsBackliner(uid) && !IsBackliner(buddy) ? buddy : uid;
        var wing = lead == uid ? buddy : uid;
        var report = (lead == uid ? a : second).ReturnReport ?? a.ReturnReport ?? second.ReturnReport;
        if (report is not {} site || !site.IsValid(EntityManager) || site.EntityId != home.EntityId)
            return false;
        // A partner can bring a different sighting from the one we
        // evaluated while resting. Check that lane before either leaves.
        foreach (var fighter in new[] { lead, wing })
        {
            var member = Comp<CMUCasteCoordinationComponent>(fighter);
            if (!NeedsFullRest(member, WoundFraction(fighter), now) ||
                !RiskyMeleePass(fighter, member, site, now)) continue;
            member.ReturnReport = site;
            member.RecoverFully = true;
            member.ReadyAtNest = false;
            return true;
        }
        StartStrike(lead, wing, site, now);
        return true;
    }

    private void StartStrike(EntityUid lead, EntityUid wing, EntityCoordinates site, TimeSpan now)
    {
        var strike = new CasteStrike(lead, wing, site, now)
        {
            ProgressPoint = _xform.GetMoverCoordinates(lead).Position,
            ProgressAt = now,
        };
        Join(lead);
        Join(wing);

        void Join(EntityUid id)
        {
            var member = Comp<CMUCasteCoordinationComponent>(id);
            var plan = Comp<CMURunnerCombatComponent>(id);
            // The Defender may have spent part of its reserve shielding
            // the gun. Only new damage counts toward the relief pass.
            if (member.Withdrawing || member.FrontGuard != null)
                member.LaunchWounds = WoundFraction(id);
            if (member.Withdrawing) Stop(id, plan);
            if (member.Escort is {} escort) ReleaseEscort(escort);
            member.ShortPass = RiskyMeleePass(id, member, site, now);
            member.RecoverFully = false;
            member.StagingGas = false;
            member.FrontGuard = null;
            member.Strike = strike;
            member.ReturnRoute = null;
            member.Peek = member.Sortie = null;
            member.BreakApproach = false;
            member.CornerStep = null;
            member.LastStep = _xform.GetMoverCoordinates(id).Position;
            member.LastMoved = now;
            member.KnownOpposition = 0;
            member.ReadyAtNest = member.Withdrawing = false;
            member.NextSupport = now;
            plan.SearchOrigin = site;
            plan.Decision = RunnerDecision.AdvancingTogether;
            plan.PlanReason = id == lead ? "Lead the approach to the shared sighting" : "Stay with the lead until contact";
            plan.NextThink = now;
        }
    }

    private bool HasBackup(EntityUid uid, CasteStrike strike)
    {
        var other = strike.Partner(uid);
        return !strike.Broken && !TerminatingOrDeleted(other) &&
               TryComp<CMUCasteCoordinationComponent>(other, out var mate) && mate.Strike == strike &&
               !mate.Withdrawing && _mob.IsAlive(other) && !HasComp<ActorComponent>(other) &&
               _coordinationHive.FromSameHive(uid, other) &&
               _xform.GetMoverCoordinates(other).EntityId == strike.Report.EntityId &&
               Vector2.DistanceSquared(_xform.GetWorldPosition(uid), _xform.GetWorldPosition(other)) <= 81;
    }

    private bool CanPickOff(EntityUid uid, EntityUid target, TimeSpan now)
    {
        if (TerminatingOrDeleted(target) || !_mob.IsAlive(target) || !CanHunt(uid, target) ||
            !_interaction.InRangeUnobstructed(uid, target, 5) ||
            !_melee.TryGetWeapon(uid, out _, out var weapon) ||
            weapon.NextAttack > now + TimeSpan.FromSeconds(0.35) ||
            !_thresholds.TryGetThresholdForState(target, MobState.Critical, out var limit) ||
            !_thresholds.TryGetIncapThreshold(uid, out var own)) return false;
        var left = limit.Value.Float() - _damage.GetTotalDamage(target).Float();
        if (left <= 0 || left > weapon.Damage.GetTotal().Float() * 0.7f) return false;
        var landing = _xform.GetMapCoordinates(target);
        var here = _xform.GetMapCoordinates(uid);
        var distance = Vector2.Distance(landing.Position, here.Position);
        if (!_steering.CanMoveStraightTo(uid, landing) ||
            distance > 2.3f && (!IsRunner(uid) || ReadyLeap(uid) == null || !HasPounceLane(uid, target))) return false;
        var covering = 0;
        foreach (var marine in _lookup.GetEntitiesInRange<MarineComponent>(here, 10))
        {
            var id = marine.Owner;
            if (id != target && _mob.IsAlive(id) && !HasComp<StunnedComponent>(id) &&
                _interaction.InRangeUnobstructed(uid, id, 10) && _interaction.InRangeUnobstructed(target, id, 10))
                covering++;
        }
        // Budget a short exposure for the hit and the return along the
        // clear approach. The target may be screened from its own team.
        var reserve = 1 - _damage.GetTotalDamage(uid).Float() / Math.Max(1, own.Value.Float());
        return reserve > 0.18f + covering * (0.16f + distance * 0.04f);
    }

    private bool SupportedLeap(EntityUid uid, EntityUid target, CasteStrike strike)
    {
        if (CanPickOff(uid, target, _time.CurTime)) return true;
        if (!HasBackup(uid, strike)) return false;
        var other = strike.Partner(uid);
        if (TryComp<CMURunnerCombatComponent>(uid, out var plan) && plan.LeapAction.Id == "ActionXenoAssault" &&
            TryComp<CMUCasteCoordinationComponent>(other, out var support) &&
            support.VolleyTarget == target && support.VolleyUntil > _time.CurTime &&
            AvailableFighter(other, support, Comp<CMUCasteCoordinationComponent>(uid).Nest) &&
            CanFireFromHere(other, target)) return true;
        if (HasComp<StunnedComponent>(other) || HasComp<ActiveDoAfterComponent>(other) ||
            !_interaction.InRangeUnobstructed(other, target, 4.5f)) return false;
        if (plan?.LeapAction.Id == "ActionXenoAssault" && (LungingAt(other, target) ||
            strike.Assault is { Hit: true } push && push.Target == target &&
            _time.CurTime - push.Issued <= TimeSpan.FromSeconds(2.3) && IsFrontliner(other) &&
            CanStrikeNow(other, target, _time.CurTime) ||
            strike.Screen != null && IsFrontliner(other) && CanStrikeNow(other, target, _time.CurTime) &&
            CanPressScreen(uid, plan, Comp<CMUCasteCoordinationComponent>(uid), _xform.GetMoverCoordinates(uid), _time.CurTime)))
            return true;

        // Leap roots the Runner on impact. A partner with sight from
        // across the room may not be able to help during that window.
        var cover = 0;
        foreach (var rifle in _lookup.GetEntitiesInRange<MarineComponent>(_xform.GetMapCoordinates(uid), 10))
        {
            var id = rifle.Owner;
            if (id == target || !_mob.IsAlive(id) || !CanHunt(uid, id) || HasComp<StunnedComponent>(id) ||
                !_interaction.InRangeUnobstructed(uid, id, 10) && !_interaction.InRangeUnobstructed(other, id, 10) ||
                !_interaction.InRangeUnobstructed(target, id, 10)) continue;
            cover++;
        }
        // An unseen side lane can reopen during the landing root. A
        // wounded Runner needs a reachable partner even on a quiet angle.
        var hurt = _thresholds.TryGetIncapThreshold(uid, out var own) &&
                   _damage.GetTotalDamage(uid).Float() >= own.Value.Float() * 0.25f;
        if (cover == 0 && !hurt) return true;
        if (!_melee.TryGetWeapon(other, out _, out var weapon)) return false;
        var reach = _range.GetUserLightAttackRange(other, target, weapon);
        var gap = Vector2.Distance(_xform.GetWorldPosition(other), _xform.GetWorldPosition(target));
        var speed = Math.Max(0.5f, Comp<Content.Shared.Movement.Components.MovementSpeedModifierComponent>(other).CurrentSprintSpeed);
        var window = !hurt && cover == 1 ? 0.45f : 0.25f;
        return weapon.NextAttack <= _time.CurTime + TimeSpan.FromSeconds(window) &&
               gap <= reach + speed * window &&
               (gap <= reach || _steering.CanMoveStraightTo(other, _xform.GetMapCoordinates(target)));
    }

    private bool AdvanceStrike(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a, TimeSpan now)
    {
        if (a.Strike is not {} strike) return false;
        if (!HasBackup(uid, strike)) return true;
        var buddy = strike.Partner(uid);
        var here = _xform.GetMoverCoordinates(uid);
        var ally = _xform.GetMoverCoordinates(buddy);
        if (now >= strike.NextReview)
        {
            strike.NextReview = now + TimeSpan.FromSeconds(0.16);
            SelectOpening(strike, now);
        }

        if (brain.EscapePoint != null || brain.TackleTarget != null || HasComp<XenoLeapingComponent>(uid) ||
            HasComp<ActiveDoAfterComponent>(uid)) return false;
        if (a.Opening == null && a.Finish == null && a.Guarding == null && strike.Screen != null &&
            CanPressScreen(uid, brain, a, here, now))
        {
            // After contact only pursue the nearby visible target. The
            // normal melee evaluator still owns the claw and its cooldown.
            if (a.PassContacts == 1 && strike.Focus is {} close && !TerminatingOrDeleted(close) &&
                _mob.IsAlive(close) && _interaction.InRangeUnobstructed(uid, close, 3.5f))
            {
                brain.Target = close;
                brain.NextThink = now;
                return false;
            }
            // A faster frontliner can reach its opener while its partner
            // is still crossing. Do not give up that hit just to reform.
            if (strike.Focus is {} victim && CanStrikeNow(uid, victim, now) &&
                Vector2.DistanceSquared(here.Position, ally.Position) <= 16)
            {
                brain.Target = victim;
                brain.NextThink = now;
                return false;
            }
            if (UseGasLane(uid, brain, strike, here, ally, now)) return true;
        }
        // Seeing a rifle across lava or through a jamb doesn't mean we can
        // walk to it. Check actual closing progress before a visible focus
        // hands the pair straight back to the combat evaluator.
        // Give the ranged partner its own firing angle before copying
        // the frontliner's detour. Otherwise the two orders can alternate.
        var checkDetour = strike.Focus != null && a.Opening == null && a.Finish == null && a.Guarding == null;
        if (checkDetour && uid == strike.Lead && TryAlternateLane(uid, brain, strike, here, now)) return true;
        if (a.Opening == null && a.Finish == null && a.Guarding == null &&
            PrepareCrossing(uid, brain, a, strike, here, now) is {} moving)
            return moving;
        if (checkDetour && uid == strike.Wing && TryAlternateLane(uid, brain, strike, here, now)) return true;
        var gap = Vector2.Distance(ally.Position, here.Position);
        if (strike.Focus is {} focus && !TerminatingOrDeleted(focus) && _mob.IsAlive(focus) &&
            _interaction.InRangeUnobstructed(uid, focus, 10))
        {
            if (brain.Target == null || brain.Decision == RunnerDecision.AdvancingTogether ||
                brain.Target != focus && now >= a.FocusUntil && !CanStrikeNow(uid, brain.Target.Value, now))
            {
                brain.Target = focus;
                brain.NextThink = now;
            }
            // Both partners have reached the fight. Native attack and
            // follow-up validation still own every cast and melee hit.
            var advance = Vector2.Distance(ally.Position, strike.Report.Position) -
                          Vector2.Distance(here.Position, strike.Report.Position);
            if (CanFireFromHere(uid, focus) || CanFireFromHere(buddy, focus) ||
                gap <= 2.4f && advance < 1.25f || CanPickOff(uid, focus, now) ||
                _interaction.InRangeUnobstructed(uid, focus, 2))
                return false;
        }
        if (a.Opening != null) return false;
        if (strike.Focus == null && StageSeparateLanes(uid, brain, strike, here, ally, now)) return true;
        if (strike.Focus == null && TryAlternateLane(uid, brain, strike, here, now)) return true;
        if (brain.FlankDestination != null)
        {
            // A solo flank can point around the far side of a building.
            // Discard its waypoints when the pair needs to close ranks.
            ClearManeuver(brain);
            _steering.Unregister(uid);
        }
        if (now - strike.Started > TimeSpan.FromSeconds(8) && now - strike.Seen > TimeSpan.FromSeconds(3))
        {
            strike.Broken = true;
            return true;
        }
        var ahead = Vector2.Distance(here.Position, strike.Report.Position) <
                    Vector2.Distance(ally.Position, strike.Report.Position);
        if (gap > (strike.Focus != null ? 1.25f : 2.4f) && ahead)
        {
            if (brain.TookHit)
            {
                Move(uid, ally, 0.75f, immediate: true);
                brain.PlanReason = "Draw fire back toward the supporting attacker";
            }
            else
            {
                _steering.Unregister(uid);
                brain.PlanReason = "Hold the approach until support catches up";
            }
        }
        else
        {
            var follow = !ahead && (gap > 1.5f || uid == strike.Wing && strike.Focus == null);
            var goal = follow ? ally : strike.Report;
            if (Vector2.Distance(here.Position, goal.Position) > 0.65f)
            {
                if (StepAroundCorner(uid, a, here, goal, now))
                {
                    brain.PlanReason = "Clear the blocked corner and rejoin the approach";
                    brain.Decision = RunnerDecision.AdvancingTogether;
                    return true;
                }
                Move(uid, goal, 0.45f, immediate: true);
            }
            else
                _steering.Unregister(uid);
            brain.PlanReason = follow ? "Follow the lead through cover" : "Approach the shared contact";
        }
        brain.Decision = RunnerDecision.AdvancingTogether;
        return true;
    }

    private bool StepAroundCorner(EntityUid uid, CMUCasteCoordinationComponent member, EntityCoordinates here,
        EntityCoordinates goal, TimeSpan now)
    {
        if (member.CornerStep is {} turn && now < member.CornerUntil &&
            Vector2.DistanceSquared(here.Position, turn.Position) > 0.09f &&
            _steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(turn)))
        {
            Move(uid, turn, 0.2f, immediate: true);
            return true;
        }
        member.CornerStep = null;
        if (Vector2.DistanceSquared(here.Position, member.LastStep) > 0.16f)
        {
            member.LastStep = here.Position;
            member.LastMoved = now;
        }
        if (now - member.LastMoved < TimeSpan.FromSeconds(0.45)) return false;
        member.LastMoved = now;
        _steering.Unregister(uid);

        // The large castes can hit the jamb even when the center line
        // looks clear. Pick a reachable floor center and sweep the body
        // against the current fixtures, including newly completed resin.
        var (layer, mask) = _physics.GetHardCollision(uid);
        var cost = float.MaxValue;
        foreach (var (poly, travel) in ReachableFloor(here, layer, mask))
        {
            var step = poly.Coordinates;
            var delta = step.Position - here.Position;
            if (travel > 3 || delta.LengthSquared() is < 0.36f or > 5.76f) continue;
            var score = Vector2.Distance(step.Position, goal.Position) + travel * 0.25f;
            if (score >= cost || !_steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(step))) continue;
            member.CornerStep = step;
            cost = score;
        }
        if (member.CornerStep is not {} point) return false;
        member.CornerUntil = now + TimeSpan.FromSeconds(0.65);
        Move(uid, point, 0.2f, immediate: true);
        return true;
    }

    private void SelectOpening(CasteStrike strike, TimeSpan now)
    {
        var best = float.PositiveInfinity;
        EntityUid? choice = null;
        var lead = _xform.GetMapCoordinates(strike.Lead);
        var wing = _xform.GetMapCoordinates(strike.Wing);
        var wingPlan = Comp<CMUCasteCoordinationComponent>(strike.Wing);
        foreach (var marine in _lookup.GetEntitiesInRange<MarineComponent>(lead, 12))
        {
            var id = marine.Owner;
            if (!_mob.IsAlive(id) || !CanHunt(strike.Lead, id) || !CanHunt(strike.Wing, id)) continue;
            var first = _interaction.InRangeUnobstructed(strike.Lead, id, 10);
            var second = _interaction.InRangeUnobstructed(strike.Wing, id, 10);
            if (!first && !second) continue;
            var point = _xform.GetMapCoordinates(id);
            var distance = Math.Max(Vector2.Distance(point.Position, lead.Position), Vector2.Distance(point.Position, wing.Position));
            var score = distance + (first && second ? 0 : 2) - (strike.Focus == id ? 1.5f : 0);
            // Keep the shared target through the wing's sidestep after a shot.
            if (wingPlan.VolleyTarget == id && wingPlan.VolleyUntil > now && first) score -= 4;
            if (first && CanStrikeNow(strike.Lead, id, now)) score -= 2.5f;
            if (second && CanStrikeNow(strike.Wing, id, now)) score -= 2.5f;
            if (_thresholds.TryGetThresholdForState(id, MobState.Critical, out var threshold))
            {
                var injury = _damage.GetTotalDamage(id).Float() / MathF.Max(1, threshold.Value.Float());
                if (injury >= 1) continue;
                score -= 4 * injury;
            }
            if (first && CanPickOff(strike.Lead, id, now) || second && CanPickOff(strike.Wing, id, now))
                score -= 4;
            if (score >= best) continue;
            best = score;
            choice = id;
        }
        strike.Focus = choice;
        if (choice is not {} picked) return;
        strike.Seen = now;
        strike.Report = _xform.ToCoordinates(strike.Report.EntityId, _xform.GetMapCoordinates(picked));
    }
}
