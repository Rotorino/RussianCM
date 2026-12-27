using System.Numerics;
using Content.Server.CMU14.Xenomorphs.Packs;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Xenonids.Construction;
using Content.Shared._RMC14.Xenonids.Crest;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared._RMC14.Xenonids.Weeds;
using Content.Shared.DoAfter;
using Robust.Shared.Map;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private SharedXenoConstructionSystem _resin = default!;

    // A launch site is a real friendly node. Spreading floor weeds further
    // down the street must not move the rally point into the firing lane.
    // The fallback is a preference during withdrawal. Leave a safe patient
    // alone and keep the normal combat nest until the fighter actually exits.
    private void ChooseZoneRecovery(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        CMUAdminXenoComponent admin, AdminXenoZone zone, TimeSpan now)
    {
        if (zone.Sources.Count == 0 || now < admin.NextRecoveryCheck || a.ReadyAtNest || a.Bombarding ||
            a.BracedForBattery || a.Guarding != null || a.PressingContact || a.Finish != null ||
            HasComp<ActiveDoAfterComponent>(uid) || HasComp<XenoLeapingComponent>(uid)) return;
        admin.NextRecoveryCheck = now + TimeSpan.FromSeconds(.35);
        var wounds = WoundFraction(uid);
        if (!a.Withdrawing && wounds < .35f || wounds < .05f || brain.RestingInCover && !brain.TookHit) return;
        var here = _xform.GetMoverCoordinates(uid);
        if (here.EntityId != admin.Pack.Grid) return;
        var best = float.MaxValue;
        EntityUid? chosen = null;
        foreach (var node in zone.Sources)
        {
            if (TerminatingOrDeleted(node) || !_coordinationHive.FromSameHive(uid, node)) continue;
            var point = _xform.GetMoverCoordinates(node);
            if (point.EntityId != here.EntityId || _weeds.GetWeedsOnFloor(point, true) != node) continue;
            var world = _xform.ToMapCoordinates(point);
            var danger = 0f;
            foreach (var (_, gun, seen) in a.RecentRifles)
                if (now - seen < TimeSpan.FromSeconds(3))
                    danger = Math.Max(danger, RecoveryRisk(gun, world));
            if (a.RecoveryThreat is {} threat && now - threat.Time < TimeSpan.FromSeconds(6))
                danger = Math.Max(danger, RecoveryRisk(threat.At, world));
            var score = Vector2.Distance(here.Position, point.Position) + danger + (node == a.Nest ? -3 : 0);
            if (score >= best) continue;
            best = score;
            chosen = node;
        }
        if (chosen == null) return;
        if (a.Nest != chosen)
        {
            a.Nest = chosen;
            a.Shelter = null;
            a.ReturnRoute = null;
            a.BestDistance = float.MaxValue;
            a.LastProgress = now;
        }
        if (a.Withdrawing) return;
        EndStrike(a);
        a.ReturnReport = brain.LastSeen ?? brain.SearchOrigin ?? a.ReturnReport;
        a.Departed = a.LastMoved = a.LastProgress = now;
        a.ExitWounds = wounds;
        a.ExitCost = 0;
        a.Withdrawing = true;
        a.NextSupport = now;
    }

    private bool RunWeedTactics(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a, TimeSpan now)
    {
        if (a.Bombarding)
        {
            if (HasComp<ActiveDoAfterComponent>(uid))
            {
                AbortUnderFire(uid, brain, a, now);
                return true;
            }
            a.Bombarding = false;
            a.NextSupport = now;
        }
        if (a.BracedForBattery)
        {
            if (_fortify.IsFortified(uid) &&
                (LocalSalvo(uid, a, now) is {} active && active.Guard == uid &&
                 HasComp<ActiveDoAfterComponent>(active.Boiler) && WoundFraction(uid) < 0.44f ||
                 !TryCasteAction(uid, brain, uid, "ActionXenoFortify")))
                return true;
            a.BracedForBattery = false;
        }
        if (now < a.NextSupport)
            return a.PressingContact || a.FrontGuard != null || a.BatteryDuty || a.Withdrawing || a.Builder || a.Finish != null || a.Guarding != null || a.ArtilleryStep || a.StagingGas;
        a.PressingContact = false;
        if (a.Nest == null && now < a.FindNestAt)
            return false;
        if (a.StagingGas && now < a.NextCloud && (!brain.TookHit || WoundFraction(uid) < 0.15f)) return true;
        var here = _xform.GetMoverCoordinates(uid);
        if (a.Nest is not {} node || TerminatingOrDeleted(node) ||
            _xform.GetMoverCoordinates(node).EntityId != here.EntityId || !_coordinationHive.FromSameHive(uid, node))
        {
            var report = a.ReturnReport ?? brain.LastSeen ?? brain.SearchOrigin;
            if (a.Withdrawing || a.Builder)
            {
                Stop(uid, brain);
                brain.SearchOrigin = report;
                brain.NextThink = now;
            }
            EndStrike(a);
            a.ReadyAtNest = a.Builder = a.Withdrawing = false;
            a.PushTarget = null;
            a.KnownOpposition = 0;
            a.Finish = null;
            a.LaunchWounds = a.ExitWounds = a.ExitCost = 0;
            a.ShortPass = a.RecoverFully = false;
            a.Covering = a.Relieving = null;
            if (a.Guarding is {} guard) ReleaseEscort(guard);
            if (a.Escort is {} escort) ReleaseEscort(escort);
            a.Shelter = a.AttackOrigin = null;
            a.CornerStep = null;
            a.BreakApproach = false;
            a.EntrySupport = null;
            a.Peek = a.Sortie = a.EmptyPost = null;
            a.LastReserveLaunch = a.Departed = default;
            a.OfferVolley = false;
            a.NestAttacker = null;
            a.AlarmUntil = default;
            a.Trail.Clear();
            a.ReturnRoute = null;
            a.RecentRifles.Clear();
            a.LastImpact = null;
            a.PassContacts = 0;
            a.ContactTarget = null;
            a.FrontGuard = null;
            a.Nest = null;
            a.FallbackNest = null;
            a.FindNestAt = now + TimeSpan.FromSeconds(2);
            TryComp<CMUCasteCombatComponent>(uid, out var kit);
            var drone = kit is { Stance: CasteStance.DefendWeeds } && kit.Attacks.ContainsKey("ActionXenoTailStab") &&
                        TryComp<XenoConstructionComponent>(uid, out var maker) &&
                        _resin.GetBuildableVariant((uid, maker), "WallXenoResin") != null;
            a.PlantAction = kit?.Preparation?.Id == "ActionXenoPlantWeedsHardy"
                ? "ActionXenoPlantWeedsHardy" : "ActionXenoPlantWeeds";
            a.FrontUntil = a.NextWall = default;
            a.WallSite = null;
            if (!drone && kit == null && !IsRunner(uid))
                return false;
            var best = 7.5f;
            foreach (var weed in _lookup.GetEntitiesInRange<XenoWeedsComponent>(_xform.GetMapCoordinates(uid), best))
            {
                var pos = _xform.GetMoverCoordinates(weed.Owner);
                var distance = Vector2.Distance(pos.Position, here.Position);
                if (pos.EntityId != here.EntityId || distance >= best || _weeds.GetWeedsOnFloor(pos, true) != weed.Owner ||
                    !_coordinationHive.FromSameHive(uid, weed.Owner))
                    continue;
                best = distance;
                a.Nest = weed.Owner;
            }
            if (a.Nest == null) return false;
            node = a.Nest.Value;
            a.ReturnReport = report;
            a.Builder = drone;
            if (drone)
            {
                // Let nearby attackers register the original rally point
                // before a builder starts a new forward node.
                Stop(uid, brain);
                a.NextSupport = now + _time.TickPeriod;
                return true;
            }
        }

        a.NextSupport = now + TimeSpan.FromSeconds(0.1);
        var home = _xform.GetMoverCoordinates(node);
        var distanceHome = Vector2.Distance(here.Position, home.Position);
        if (a.Builder) ChooseSupportAura(uid, a, now);
        if (!a.Withdrawing && (a.Trail.Count == 0 || Vector2.DistanceSquared(here.Position, a.Trail[^1].Position) >= 0.64f))
        {
            if (a.Trail.Count >= 24) a.Trail.RemoveAt(0);
            a.Trail.Add(here);
        }
        if (!_thresholds.TryGetIncapThreshold(uid, out var limit)) return false;
        var wounds = _damage.GetTotalDamage(uid).Float() / MathF.Max(1, limit.Value.Float());
        if (HasComp<XenoCrestComponent>(uid) && a.Guarding == null && a.Escort == null && a.Finish == null &&
            a.Opening == null && a.PassContacts == 0 && wounds < (a.BatteryDuty ? 0.44f : 0.22f) &&
            !HasComp<Robust.Shared.Player.ActorComponent>(uid) && !_flames.IsOnFire(uid) &&
            !HasComp<Content.Shared.Stunnable.StunnedComponent>(uid) && !HasComp<XenoLeapingComponent>(uid) &&
            ProtectBattery(uid, brain, a, here, now)) return true;
        a.BatteryDuty = false;
        if (HasComp<XenoCrestComponent>(uid) &&
            JoinFront(uid, brain, a, here, now, wounds, IncomingRate(brain.IncomingHits, now) / limit.Value.Float()))
            return true;
        if (now >= a.AbortUntil && now < a.AlarmUntil && a.Withdrawing && !a.Builder && distanceHome <= 3 &&
            RespondAtNest(uid, brain, a, wounds, home, now)) return true;
        if (a.PassContacts > 0 && now - a.LastContact > TimeSpan.FromSeconds(2))
        {
            a.PassContacts = 0;
            a.ContactTarget = null;
        }
        if (a.ArtilleryStep && now >= a.NextBombardCheck) a.ArtilleryStep = false;
        var pressed = brain.TookHit && IncomingRate(brain.IncomingHits, now) > limit.Value.Float() * 0.33f;
        // Count new damage on this pass, keeping a hard reserve for the exit.
        a.LaunchWounds = Math.Min(a.LaunchWounds, wounds);
        var taken = wounds - a.LaunchWounds;
        var artillery = IsArtillery(uid);
        var cooling = artillery && (now < a.AbortUntil ||
            a.Salvo is {} salvo && now - salvo.Started < TimeSpan.FromSeconds(11));
        // An occupied guard can take more than a travelling builder, but
        // still needs a reserve to return under the current rate of fire.
        if (a.Builder && !a.Withdrawing && a.Guarding == null && a.Finish == null &&
            wounds < BatteryReserve && wounds + IncomingRate(brain.IncomingHits, now) * 0.5f / limit.Value.Float() < 0.5f &&
            ProtectBattery(uid, brain, a, here, now)) return true;
        var crossing = CanPressScreen(uid, brain, a, here, now);
        var spent = a.PassContacts >= 2 ||
                    a.PassContacts > 0 && !crossing && (a.ShortPass || taken >= 0.08f || a.Strike?.Screen != null);
        var withdraw = a.Builder ? wounds >= 0.13f :
            cooling || artillery && wounds >= 0.24f || spent || a.BreakApproach ||
            !crossing && (wounds >= 0.45f || taken >= 0.24f || pressed && taken >= 0.12f);
        if (a.BreachTarget != null && wounds < .5f && !a.Withdrawing && !a.BreakApproach)
            return false;
        if (a.Guarding is {} duty && CoverWithdrawal(uid, brain, a, duty, wounds, withdraw, now))
            return true;
        if (!a.Withdrawing && !a.Builder && (a.Finish != null || withdraw || a.PassContacts > 0) &&
            TryFinishTogether(uid, brain, a, now))
            return true;
        // A pass count alone says nothing about the next reachable hit.
        // Keep the short-pass exit as a fallback if the exchange is unsafe.
        if (!cooling && PressContact(uid, brain, a, here, wounds, Math.Max(1, limit.Value.Float()), now))
            return true;
        if (a.Finish == null && a.Guarding == null && a.Opening == null &&
            a.PassContacts == 0 && !HasComp<XenoLeapingComponent>(uid))
        {
            if (!a.Builder && (!withdraw || a.Withdrawing) &&
                ((!pressed || wounds < 0.16f) && wounds < 0.36f && RespondToGas(uid, brain, a, here, now) ||
                 !brain.TookHit && wounds < 0.32f && BombardLane(uid, brain, a, here, now))) return true;
        }
        a.StagingGas = false;
        var lostSupport = a.Strike is {} strike && !HasBackup(uid, strike) ||
            !a.Withdrawing && !a.Builder && (IsLastAttacker(uid, a, brain, now) ||
                RecallIdleFighter(uid, a, brain, home, now));
        if (!a.Withdrawing && !a.Builder && !withdraw && lostSupport && brain.Target is {} pick &&
            CanPickOff(uid, pick, now))
        {
            EndStrike(a);
            brain.PlanReason = "Finish the exposed marine before falling back";
            return false;
        }
        if (!a.Withdrawing && !a.Builder && !withdraw && lostSupport && a.Strike is {} broken &&
            TryRelief(uid, brain, a, broken, home, wounds, now))
            return true;
        // Cover the departing wing with a shot from here, without walking
        // into its old lane or committing to an unsupported solo chase.
        if (!a.Withdrawing && !a.Builder && !withdraw && lostSupport && wounds < 0.26f &&
            a.Strike is {} last && now >= a.NextPeel && !brain.TookHit && !IsArtillery(uid) &&
            (brain.Target ?? last.Focus) is {} rifle && !TerminatingOrDeleted(rifle) &&
            _mob.IsAlive(rifle) && CanHunt(uid, rifle) && _interaction.InRangeUnobstructed(uid, rifle, 10) &&
            RangedResponse(uid, rifle, Vector2.Distance(_xform.GetWorldPosition(uid), _xform.GetWorldPosition(rifle))) is {} shot &&
            TryCasteAction(uid, brain, rifle, shot))
        {
            _steering.Unregister(uid);
            a.NextPeel = now + TimeSpan.FromSeconds(0.75);
            brain.Decision = RunnerDecision.HoldingFiringLane;
            brain.PlanReason = "Cover the departing wing before falling back";
            return true;
        }
        if (!a.Withdrawing && !a.Builder && !withdraw && !lostSupport)
            return RotateBeforeBreak(uid, brain, a, home, wounds, now);
        if (HasComp<XenoLeapingComponent>(uid) || HasComp<ActiveDoAfterComponent>(uid))
            return a.Withdrawing || a.Builder;
        if (!a.Withdrawing && (withdraw || lostSupport))
        {
            var prior = a.Strike;
            a.BreakApproach = false;
            if (lostSupport && !withdraw && brain.Target is {} pursuer && !TerminatingOrDeleted(pursuer) &&
                _mob.IsAlive(pursuer) && _interaction.InRangeUnobstructed(uid, pursuer, 7))
            {
                // Spend a ready ranged interrupt or a close sweep while
                // breaking contact. Never move farther in to reach it.
                if (IsRunner(uid))
                    TryCasteAction(uid, brain, pursuer, "ActionXenoBoneChips");
                else if (_interaction.InRangeUnobstructed(uid, pursuer, 1.5f))
                    TryCasteAction(uid, brain, pursuer, "ActionXenoTailSweep");
            }
            if (!a.Builder)
            {
                a.ExitWounds = wounds;
                a.ExitCost = 0;
                a.KnownOpposition = Math.Max(a.KnownOpposition, EstimateOpposition(uid, brain, now));
                if (a.Strike is {} departing)
                {
                    a.ReturnReport = departing.Report;
                    EndStrike(a);
                }
            }
            a.PushTarget = null;
            a.PushReport = null;
            a.ReadyAtNest = false;
            a.ReturnReport = brain.LastSeen ?? brain.SearchOrigin ?? a.ReturnReport;
            if (brain.LastSeen is {} seen && seen.IsValid(EntityManager) &&
                (a.RecoveryThreat == null || brain.SeenAt > a.RecoveryThreat.Value.Time))
                a.RecoveryThreat = (_xform.ToMapCoordinates(seen), brain.SeenAt);
            a.Withdrawing = true;
            a.ReturnRoute = null;
            a.CornerStep = null;
            a.Departed = a.LastProgress = a.LastMoved = now;
            // Fill a gap in the assault before assigning a healthy
            // partner to guard the withdrawal of a different fighter.
            if (withdraw && prior is { Screen: {} screen } && now - screen.Started < TimeSpan.FromSeconds(12))
            {
                var other = prior.Partner(uid);
                if (!TerminatingOrDeleted(other) && TryComp<CMUCasteCoordinationComponent>(other, out var mate) &&
                    mate.Strike == prior && mate.PassContacts == 0 && !mate.BreakApproach && mate.Finish == null &&
                    mate.Opening == null && mate.Nest is {} nest && !TerminatingOrDeleted(nest) &&
                    TryComp<CMURunnerCombatComponent>(other, out var supporting))
                    TryRelief(other, supporting, mate, prior, _xform.GetMoverCoordinates(nest), WoundFraction(other), now);
            }
            RequestCover(uid, brain, a, now);
            a.LastStep = here.Position;
            a.BestDistance = distanceHome;
            a.PassContacts = 0;
            a.ContactTarget = null;
            a.ShortPass = false;
            if (a.Opening is {} call) Coordination?.Invoke(call, "Lost");
            Stop(uid, brain);
        }
        if (a.Withdrawing)
        {
            if (HasComp<XenoLeapingComponent>(uid)) return true;
            if (TrySortie(uid, brain, a, here, home, wounds, now)) return true;
            // A Warrior can still be dragging its Lunge victim when its
            // partner breaks off. Do not drag through a second rifle lane.
            if (_pulling.GetPulling(uid) is {} captive && HasComp<MarineComponent>(captive) &&
                (a.KnownOpposition >= 2 || a.RecentRifles.Exists(s =>
                    s.Shooter != captive && now - s.Seen < TimeSpan.FromSeconds(0.8))))
                _rmcPulling.TryStopUserPullIfPulling(uid, captive);
            var pinned = distanceHome < 3.5f && now < a.AlarmUntil &&
                (a.ReturnRoute?.Shelter != null || a.RecentRifles.Exists(g => now - g.Seen < TimeSpan.FromSeconds(1.5)));
            if (!pinned && a.ReturnRoute == null && distanceHome < 4 && now < a.AlarmUntil && a.AttackOrigin is {} threat &&
                SeekProtectedWeeds(uid, brain, a, here, home, threat, now)) return true;
            if (!a.ReadyAtNest && (brain.TookHit || brain.Decision == RunnerDecision.ReturningToWeeds))
                RequestCover(uid, brain, a, now);
            if (a.ReadyAtNest && !a.Builder)
            {
                foreach (var enemy in _lookup.GetEntitiesInRange<MarineComponent>(_xform.GetMapCoordinates(uid), 5))
                {
                    if (!CanPickOff(uid, enemy.Owner, now)) continue;
                    a.ReadyAtNest = a.Withdrawing = false;
                    Stop(uid, brain);
                    brain.Target = enemy.Owner;
                    a.FocusUntil = now + TimeSpan.FromSeconds(0.6);
                    brain.NextThink = now;
                    return false;
                }
            }
            var onWeeds = _weeds.IsOnFriendlyWeeds(uid);
            a.ExitCost = Math.Max(a.ExitCost, wounds - a.ExitWounds);
            if (!cooling && TryPressureFromWeeds(uid, brain, a, here, home, wounds, onWeeds, now)) return true;
            if (!cooling && onWeeds && TryRecoveryShift(uid, brain, a, here, home, wounds, now))
                return true;
            var ready = onWeeds && CanRotate(uid, a, wounds, now) &&
                        (wounds <= 0.09f || a.ReadyAtNest || HasRotationOpportunity(uid, a, now));
            // A distant sighting by itself must not break a safe rally.
            // Fight a close breach with the ordinary defensive evaluator.
            if (a.ReadyAtNest && onWeeds && !brain.TookHit && ready &&
                !VisibleRifle(uid, 3, out _) && Rally(uid, brain, a, home, now))
                return true;
            // A short ranged pass needs no melee partner. A healthy
            // reserve can cover recovery without waiting for the pair.
            if (!a.ReadyAtNest && !ready && onWeeds && distanceHome <= 2.5f &&
                wounds <= 0.16f && now - a.Departed > TimeSpan.FromSeconds(2) &&
                !cooling && LaunchSortie(uid, brain, a, home, now)) return true;
            var sheltering = a.ReturnRoute?.Shelter is {} refuge &&
                             Vector2.DistanceSquared(here.Position, refuge.Position) < 0.36f;
            var arrived = onWeeds && (a.ReturnRoute?.Shelter != null ? sheltering : distanceHome <= 2.5f) &&
                          a.ReturnRoute?.TakingCover != true &&
                          !brain.TookHit && !VisibleRifle(uid, 10, out _) &&
                          !UnsafeRecovery(a, _xform.ToMapCoordinates(here), now);
            if (!arrived || !ready)
                a.ReadyAtNest = false;
            if (distanceHome < a.BestDistance - 0.3f)
            {
                a.BestDistance = distanceHome;
                a.LastProgress = now;
            }
            // A failed route is not permission for an injured gun to
            // switch back to pursuit. Keep pathfinding to the rear.
            if (!arrived && (now - a.LastProgress < TimeSpan.FromSeconds(3) ||
                pinned || a.ReturnRoute?.TakingCover == true || artillery && (wounds >= 0.2f || cooling)))
            {
                if (brain.RestingInCover) LeaveRest(uid, brain);
                brain.Decision = RunnerDecision.ReturningToWeeds;
                brain.Exchange = ExchangeDecision.Withdraw;
                brain.PlanReason = "Break off and return to the rear weed node";
                brain.TookHit = false;
                FireWhileLeaving(uid, brain, a, now);
                ReturnToWeeds(uid, brain, a, here, home, now);
                return true;
            }
            if (arrived && distanceHome <= 2.5f)
            {
                a.Trail.Clear();
                a.ReturnRoute = null;
            }
            if (arrived && !ready)
            {
                a.LastProgress = now;
                brain.Decision = RunnerDecision.HealingOnWeeds;
                brain.PlanReason = a.RecoverFully && wounds > 0
                    ? "Heal fully before crossing the exposed melee approach"
                    : "Rest on friendly weeds before another pass";
                _steering.Unregister(uid);
                // Native rest is refused while the Defender is braced.
                // Keep the crest down during the retreat, raise it in shelter.
                if (TryComp<XenoCrestComponent>(uid, out var crest) && crest.Lowered)
                {
                    TryCasteAction(uid, brain, uid, "ActionXenoToggleCrest");
                    brain.PlanReason = "Raise the crest to rest under cover";
                    return true;
                }
                if (!brain.RestingInCover && !brain.TookHit)
                    TryCasteAction(uid, brain, uid, "ActionXenoRest");
                brain.RestingInCover = HasComp<XenoRestingComponent>(uid);
                brain.TookHit = false;
                return true;
            }
            if (brain.RestingInCover)
            {
                LeaveRest(uid, brain);
                if (brain.RestingInCover) return true;
            }
            if (arrived && !a.Builder && Rally(uid, brain, a, home, now))
                return true;
            a.ReadyAtNest = false;
            Stop(uid, brain);
            a.Withdrawing = false;
            if (!arrived || !ready)
            {
                // Ordinary search may resume before the next nest scan.
                // Keep the last real source for any intervening attack.
                a.FallbackNest = node;
                a.Nest = null;
                a.Builder = false;
                a.FindNestAt = now + TimeSpan.FromSeconds(4);
            }
            brain.SearchOrigin = a.ReturnReport;
            brain.NextThink = now;
            if (!a.Builder) return false;
        }
        return ScreenRetreat(uid, brain, a, here, home, now);
    }

    private bool VisibleRifle(EntityUid uid, float range, out EntityUid contact)
    {
        contact = default;
        foreach (var marine in _lookup.GetEntitiesInRange<MarineComponent>(_xform.GetMapCoordinates(uid), range))
        {
            if (!CanHunt(uid, marine.Owner) || !_mob.IsAlive(marine.Owner) ||
                !_interaction.InRangeUnobstructed(uid, marine.Owner, range)) continue;
            contact = marine.Owner;
            return true;
        }
        return false;
    }

    // Only one builder per local attack leaves the screen. A plant is
    // always made on the Drone's own tile through the ordinary action.
    private bool ForwardPlant(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates here, TimeSpan now)
    {
        if (now < a.NextPush || ReadyAction(uid, a.PlantAction) == null) return false;
        // A partner can report contact around a corner. Only the
        // observed tile is shared until this Drone has its own view.
        EntityCoordinates? sighting = null;
        var nearby = _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(uid), 10);
        EntityUid? choice = null;
        var best = 8f;
        foreach (var friend in nearby)
        {
            var id = friend.Owner;
            if (id == uid || friend.Comp.Nest != a.Nest || !_mob.IsAlive(id) || HasComp<ActorComponent>(id) ||
                !_coordinationHive.FromSameHive(uid, id)) continue;
            if (friend.Comp.Builder)
            {
                if (friend.Comp.PushTarget != null && now < friend.Comp.PushUntil) return false;
                continue;
            }
            if (friend.Comp.Withdrawing || !TryComp<CMURunnerCombatComponent>(id, out var plan) ||
                plan.Target is not {} marine || TerminatingOrDeleted(marine) || !_mob.IsAlive(marine) ||
                !_interaction.InRangeUnobstructed(id, marine, 4.5f)) continue;
            var at = _xform.GetMoverCoordinates(marine);
            if (at.EntityId != here.EntityId || _weeds.GetWeedsOnFloor(at, true) != null) continue;
            var distance = Vector2.Distance(here.Position, at.Position);
            if (distance > best || a.PushTarget is {} committed && committed != marine) continue;
            sighting = at;
            best = distance;
            choice = marine;
        }
        if (a.PushTarget == null && choice != null)
        {
            a.PushTarget = choice;
            a.PushUntil = now + TimeSpan.FromSeconds(1.8);
        }
        if (a.PushTarget is not {} target) return false;
        a.PushReport = sighting ?? a.PushReport;
        if (a.PushReport is not {} goal || now > a.PushUntil ||
            choice == null && Vector2.Distance(here.Position, goal.Position) > 1.5f ||
            EstimateOpposition(uid, brain, now) >= 3)
        {
            // Against several rifles, seed the exit from here instead
            // of overtaking the fighters to plant under their target.
            if (Vector2.DistanceSquared(here.Position, _xform.GetMoverCoordinates(a.Nest!.Value).Position) >= 9 &&
                _weeds.GetWeedsOnFloor(here, true) == null && TryCasteAction(uid, brain, uid, a.PlantAction))
            {
                brain.Decision = RunnerDecision.PlantingWeeds;
                brain.PlanReason = "Seed the withdrawal lane before crossing exposed ground";
                a.NextPlant = now + TimeSpan.FromSeconds(2);
            }
            a.PushTarget = null;
            a.PushReport = null;
            a.NextPush = now + TimeSpan.FromSeconds(2);
            Move(uid, _xform.GetMoverCoordinates(a.Nest!.Value), 0.6f, immediate: true);
            return true;
        }
        brain.PlanReason = "Plant at the contested tile while an ally engages";
        brain.Decision = RunnerDecision.PushingWeeds;
        if (!TerminatingOrDeleted(target) && _interaction.InRangeUnobstructed(uid, target, 8))
            brain.Target = target;
        a.NextSupport = now + _time.TickPeriod;
        if (Vector2.Distance(here.Position, goal.Position) > 0.9f)
        {
            Move(uid, goal, 0.35f, immediate: true);
            return true;
        }
        if (_weeds.GetWeedsOnFloor(here, true) == null && TryCasteAction(uid, brain, uid, a.PlantAction))
            brain.Decision = RunnerDecision.PlantingWeeds;
        a.PushTarget = null;
        a.PushReport = null;
        a.NextPush = now + TimeSpan.FromSeconds(5);
        a.NextPlant = now + TimeSpan.FromSeconds(2);
        Move(uid, _xform.GetMoverCoordinates(a.Nest!.Value), 0.6f, immediate: true);
        return true;
    }

    private bool ScreenRetreat(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates here, EntityCoordinates home, TimeSpan now)
    {
        a.NextSupport = now + TimeSpan.FromSeconds(0.25);
        brain.Decision = RunnerDecision.Screening;
        brain.PlanReason = "Keep the return route weeded behind the attackers";
        brain.Target = brain.SupportingMarine = null;
        brain.TookHit = false;
        var position = _xform.GetMapCoordinates(uid);
        if (now < a.AlarmUntil && a.AttackOrigin is {} danger && !VisibleRifle(uid, 2.3f, out _))
        {
            if (!SeekProtectedWeeds(uid, brain, a, here, home, danger, now))
                _steering.Unregister(uid);
            return true;
        }
        if (ForwardPlant(uid, brain, a, here, now))
            return true;
        var front = home.Position;
        var furthest = 0f;
        var forward = false;
        var engaged = false;
        foreach (var friend in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(position, 14))
        {
            if (friend.Comp.Builder && friend.Owner != uid && friend.Comp.Nest == a.Nest &&
                _mob.IsAlive(friend.Owner) && !friend.Comp.Withdrawing && !HasComp<ActorComponent>(friend.Owner) &&
                friend.Owner.Id < uid.Id)
                forward = true;
            if (friend.Comp.Builder || friend.Comp.Withdrawing || friend.Comp.Nest != a.Nest ||
                !_mob.IsAlive(friend.Owner) || HasComp<ActorComponent>(friend.Owner)) continue;
            var at = _xform.GetMoverCoordinates(friend.Owner);
            var distance = Vector2.Distance(at.Position, home.Position);
            if (at.EntityId != here.EntityId) continue;
            var fighting = friend.Comp.LastRifleHit != default && now - friend.Comp.LastRifleHit < TimeSpan.FromSeconds(2) ||
                TryComp<CMURunnerCombatComponent>(friend.Owner, out var ally) && ally.Target != null;
            if (engaged && !fighting || engaged == fighting && distance <= furthest) continue;
            engaged = fighting;
            furthest = distance;
            front = at.Position;
        }
        // The forward weeds take several seconds to spread. Remember
        // the exit while the first wave runs back through it.
        if (furthest > 3 && (engaged || now >= a.FrontUntil ||
            furthest >= Vector2.Distance(a.Front, home.Position)))
        {
            a.Front = front;
            a.FrontUntil = now + TimeSpan.FromSeconds(6);
        }
        if (now < a.FrontUntil)
        {
            front = a.Front;
            furthest = Vector2.Distance(front, home.Position);
        }
        var liveFront = now < a.FrontUntil;
        var axis = Bearing(!liveFront && a.ReturnReport is {} report && report.EntityId == home.EntityId
            ? report.Position - home.Position : front - home.Position);
        if (axis.LengthSquared() < 0.5f) axis = Vector2.UnitX;
        var goal = home.Offset(axis * Math.Clamp(furthest - 3.5f, 0, 8));
        if (forward && furthest > 3 && now >= a.NextPush &&
            Vector2.Distance(here.Position, front) < 8)
        {
            // One Drone follows the current lead, leaving its partner to
            // extend the screen. Avoid using the stale front for a push.
            foreach (var fighter in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(position, 9))
            {
                if (fighter.Comp.Nest != a.Nest || fighter.Comp.Builder || fighter.Comp.Withdrawing ||
                    !_mob.IsAlive(fighter.Owner) || HasComp<ActorComponent>(fighter.Owner)) continue;
                var point = _xform.GetMoverCoordinates(fighter.Owner);
                if (Vector2.Distance(point.Position, front) > 1.5f) continue;
                goal = point;
                brain.PlanReason = "Follow the forward attacker while another Drone screens";
                break;
            }
        }
        if (VisibleRifle(uid, 2.3f, out var close))
        {
            if (now >= a.NextPeel)
            {
                a.NextPeel = now + TimeSpan.FromSeconds(2);
                TryCasteAction(uid, brain, close, "ActionXenoTailStab");
            }
            brain.PlanReason = "Screen a pursuer and fall back";
            Move(uid, home, 0.55f, immediate: true);
            return true;
        }
        if (now >= a.NextPlant && Vector2.Distance(here.Position, home.Position) >= 3 &&
            _weeds.GetWeedsOnFloor(here, true) == null)
        {
            a.NextPlant = now + TimeSpan.FromSeconds(1);
            var nearby = false;
            foreach (var weed in _lookup.GetEntitiesInRange<XenoWeedsComponent>(position, 2.8f))
            {
                if (_weeds.GetWeedsOnFloor(_xform.GetMoverCoordinates(weed.Owner), true) != weed.Owner) continue;
                nearby = true;
                break;
            }
            if (!nearby && TryCasteAction(uid, brain, uid, a.PlantAction))
            {
                brain.Decision = RunnerDecision.PlantingWeeds;
                a.NextPlant = now + TimeSpan.FromSeconds(3);
                return true;
            }
        }
        if (now >= a.NextWall && TryComp<XenoConstructionComponent>(uid, out var builder) &&
            BuildScreen(uid, brain, builder, a, here, home, axis, liveFront ? furthest : 0, now))
            return true;
        if (VisibleRifle(uid, 7, out _))
            goal = home;

        if (Vector2.Distance(here.Position, goal.Position) > 0.85f)
            Move(uid, goal, 0.55f);
        else
            _steering.Unregister(uid);
        return true;
    }
}
