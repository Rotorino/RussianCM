using System.Numerics;
using Content.Server.NPC.Pathfinding;
using Content.Shared._RMC14.Marines;
using Content.Shared.Actions.Components;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.Rest;
using Content.Shared._RMC14.Xenonids.ScissorCut;
using Content.Shared._RMC14.Xenonids.Plasma;
using Content.Shared.Movement.Components;
using Content.Shared._RMC14.Xenonids.Projectile.Spit.Ball;
using Content.Shared.Mobs;
using Content.Shared.Stunnable;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatSystem
{
    // Acid Ball roots its caster while charging. Only the native projectile
    // handler knows whether the charge completed and plasma was available.
    private void OnBallReleased(Entity<CMUCasteCoordinationComponent> ent, ref XenoAcidBallDoAfterEvent args)
    {
        if (ent.Comp.ChargingBall is not {} target) return;
        var call = ent.Comp.BallCall;
        ent.Comp.ChargingBall = null;
        ent.Comp.BallCall = null;
        var fired = args.Handled && !args.Cancelled;
        if (fired)
        {
            if (call?.Opener == "CoverRetreat")
            {
                ent.Comp.Covering = call.Caller;
                ent.Comp.CoveredAt = _time.CurTime;
                ent.Comp.NextCall = _time.CurTime + TimeSpan.FromSeconds(0.3);
            }
            CallPartner(ent.Owner, target, "ActionXenoAcidBall");
        }
        if (call != null) Coordination?.Invoke(call, fired ? "Cast" : "Lost");
    }

    private static bool IsVolley(string action) =>
        action is "ActionXenoSpit" or "ActionXenoSpitPraetorian" or "ActionXenoAcidBall";

    private bool MeleeAtLanding(EntityUid uid, EntityUid target, CMUCasteCoordinationComponent a)
    {
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(target), 2.5f))
        {
            var id = ally.Owner;
            if (id == uid || ally.Comp.Withdrawing || !AvailableFighter(id, ally.Comp, a.Nest) ||
                !_coordinationHive.FromSameHive(uid, id) || !TryComp<CMURunnerCombatComponent>(id, out var plan) ||
                plan.Target != target || plan.Disengaging || plan.EscapePoint != null ||
                !TryComp<CMUCasteCombatComponent>(id, out var kit) || kit.FiringDistance > 0 ||
                !_interaction.InRangeUnobstructed(id, target, 2.5f)) continue;
            return true;
        }
        return false;
    }

    private bool CanFireFromHere(EntityUid uid, EntityUid target)
    {
        if (!TryComp<CMUCasteCombatComponent>(uid, out var kit) || kit.FiringDistance <= 0 ||
            !_interaction.InRangeUnobstructed(uid, target, 10)) return false;
        var gap = Vector2.Distance(_xform.GetWorldPosition(uid), _xform.GetWorldPosition(target));
        return RangedResponse(uid, target, gap) != null ||
               TryComp<CMUCasteCoordinationComponent>(uid, out var a) &&
               a.VolleyTarget == target && a.VolleyUntil > _time.CurTime &&
               !HasBallisticCover(_xform.GetMapCoordinates(uid), _xform.GetMapCoordinates(target));
    }

    private bool CanStrikeNow(EntityUid uid, EntityUid target, TimeSpan now)
    {
        if (TerminatingOrDeleted(target) || !_mob.IsAlive(target) ||
            !TryComp<CMUCasteCombatComponent>(uid, out var kit) ||
            !_interaction.InRangeUnobstructed(uid, target, 10) ||
            _thresholds.TryGetThresholdForState(target, MobState.Critical, out var limit) &&
            _damage.GetTotalDamage(target) >= limit.Value) return false;

        if (kit.FiringDistance > 0) return CanFireFromHere(uid, target);
        if (kit.Opener?.Id is not ("ActionXenoLunge" or "ActionXenoScissorCut")) return false;
        var gap = Vector2.Distance(_xform.GetWorldPosition(uid), _xform.GetWorldPosition(target));
        if (_melee.TryGetWeapon(uid, out _, out var weapon) && weapon.NextAttack <= now &&
            gap <= _range.GetUserLightAttackRange(uid, target, weapon)) return true;
        return kit.Opener is {} opener && kit.Attacks.TryGetValue(opener, out var reach) &&
               gap <= reach && ReadyAction(uid, opener.Id) != null && HasPounceLane(uid, target) ||
               kit.Opener?.Id == "ActionXenoScissorCut" && ReadyAssault(uid, target, gap);
    }

    private bool ReadyAssault(EntityUid uid, EntityUid target, float gap) =>
        TryComp<XenoLeapComponent>(uid, out var leap) && gap <= (float) leap.Range &&
        ReadyLeap(uid) != null && HasPounceLane(uid, target);

    // A cut can reach across the last few tiles without spending Assault.
    // Only walk into the next burst if we can also clear it on the way out.
    private bool TryCutAndEscape(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent member, EntityUid target, float gap, int guns, TimeSpan now)
    {
        if (!member.ShortPass && member.Strike == null || member.PassContacts > 0 || member.BreakApproach ||
            !TryComp<XenoScissorCutComponent>(uid, out var cut) || gap > cut.Range + 1 ||
            !TryComp<XenoLeapComponent>(uid, out var leap) || ReadyLeap(uid) == null ||
            ReadyAction(uid, "ActionXenoScissorCut") == null ||
            !TryComp<XenoPlasmaComponent>(uid, out var plasma) ||
            !_supportPlasma.HasPlasma((uid, plasma), leap.PlasmaCost + 25) ||
            !_thresholds.TryGetIncapThreshold(uid, out var limit)) return false;
        var here = _xform.GetMoverCoordinates(uid);
        var (layer, mask) = _physics.GetHardCollision(uid);
        var exit = false;
        for (var i = member.Trail.Count - 1; i >= 0; i--)
        {
            var back = member.Trail[i];
            if (back.EntityId != here.EntityId) break;
            var distance = Vector2.Distance(here.Position, back.Position);
            if (distance < 1.75f || distance > (float) leap.Range ||
                !ClearReturnStep(uid, here, back, layer, mask)) continue;
            exit = true;
            break;
        }
        if (!exit) return false;

        if (gap <= cut.Range)
        {
            if (!TryCasteAction(uid, brain, target, "ActionXenoScissorCut")) return false;
            // The cut reaches beyond claw range. A hit buys a chance to
            // close, even when the old screen has drifted off the mark.
            var follow = member.PassContacts > 0 && member.LastContact == now;
            member.BreakApproach = !follow;
            member.NextSupport = now;
            brain.Decision = RunnerDecision.UsingCasteAbility;
            brain.PlanReason = follow ? "Check the opening for a claw after Scissor Cut" :
                "Cut from reach and keep Assault for the exit";
            return true;
        }

        var speed = Math.Max(1, Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed);
        var crossing = (gap - cut.Range) / speed;
        var dps = Math.Max(IncomingRate(brain.IncomingHits, now), guns * 90);
        var cost = dps * (crossing + 0.25f) / limit.Value.Float();
        if (WoundFraction(uid) + cost > 0.52f ||
            !_steering.CanMoveStraightTo(uid, _xform.GetMapCoordinates(target))) return false;
        brain.Decision = RunnerDecision.ClosingToStrike;
        brain.PlanReason = "Walk into Scissor Cut range and save Assault";
        brain.NextThink = now + _time.TickPeriod;
        Move(uid, _xform.GetMoverCoordinates(target), cut.Range - 0.2f, immediate: true);
        return true;
    }

    // A volley is a short opportunity to cross a lane, never a stun or a
    // guarantee of damage. Check who can still follow through at the far end.
    private bool CoordinateEntry(EntityUid uid, CMURunnerCombatComponent brain, EntityUid target,
        Vector2 offset, TimeSpan now)
    {
        if (!TryComp<CMUCasteCoordinationComponent>(uid, out var a) || a.Nest == null ||
            !TryComp<CMUCasteCombatComponent>(uid, out var kit) ||
            kit.Opener?.Id is not ("ActionXenoLunge" or "ActionXenoScissorCut") ||
            a.Withdrawing || a.Finish != null || a.PassContacts > 0 && a.Strike?.Screen != null ||
            brain.EscapePoint != null || brain.Disengaging ||
            HasComp<XenoLeapingComponent>(uid) || !AvailableFighter(uid, a, a.Nest)) return false;
        var gap = offset.Length();
        if (gap <= 1.5f || gap > (a.Strike == null ? 7 : 10) || CanPickOff(uid, target, now) || !CanHunt(uid, target)) return false;
        var warrior = kit.Opener?.Id == "ActionXenoLunge";
        var inReach = warrior
            ? ReadyAction(uid, "ActionXenoLunge") is {} lunge &&
              TryComp<EntityTargetActionComponent>(lunge.Owner, out var targeting) &&
              _actions.ValidateEntityTarget(uid, target, (lunge.Owner, targeting)) &&
              HasPounceLane(uid, target)
            : gap > 2.5f && ReadyAssault(uid, target, gap);
        var guns = EstimateOpposition(uid, brain, now);
        if (guns < 2 && a.Strike == null) return false;
        a.EntrySupport = null;
        var melee = false;
        var approaching = false;
        var volley = a.Strike is {} strike && strike.Lead == uid &&
                     TryComp<CMUCasteCoordinationComponent>(strike.Wing, out var shooter) &&
                     shooter.VolleyTarget == target && shooter.VolleyUntil > now && HasBackup(uid, strike);
        CasteOpening? request = null;
        var best = float.MaxValue;
        foreach (var friend in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(uid), 9))
        {
            var id = friend.Owner;
            var mate = friend.Comp;
            if (id == uid || !AvailableFighter(id, mate, a.Nest) || mate.Withdrawing && !mate.ReadyAtNest ||
                !_coordinationHive.FromSameHive(uid, id) || !TryComp<CMURunnerCombatComponent>(id, out var other) ||
                other.Disengaging || other.EscapePoint != null || HasComp<XenoRestingComponent>(id) ||
                !TryComp<CMUCasteCombatComponent>(id, out var partner) || !CanHunt(id, target) ||
                !_interaction.InRangeUnobstructed(id, target, 10)) continue;
            var distance = Vector2.Distance(_xform.GetWorldPosition(id), _xform.GetWorldPosition(target));
            if (partner.FiringDistance <= 0)
            {
                if (mate.Withdrawing) continue;
                if (distance <= 2.5f || other.Target == target &&
                    (HasComp<XenoLeapingComponent>(id) || LungingAt(id, target) || CanStrikeNow(id, target, now))) melee = true;
                else if (other.Target == target && partner.Opener?.Id == "ActionXenoScissorCut" &&
                         TryComp<XenoLeapComponent>(id, out var leap) && distance <= (float) leap.Range + 0.8f &&
                         ReadyLeap(id) != null && HasPounceLane(id, target)) approaching = true;
                continue;
            }
            if (mate.VolleyTarget == target && mate.VolleyUntil > now)
            {
                volley = true;
                a.EntrySupport = mate.VolleyAction;
            }
            if (volley || now < a.NextVolley || mate.Opening != null || mate.Finish != null ||
                mate.NextPeel > now || HasComp<XenoLeapingComponent>(id) ||
                RangedResponse(id, target, distance) is not {} shot) continue;
            var cost = distance - (a.Strike != null && mate.Strike == a.Strike ? 4 : 0)
                - (other.Target == target ? 2 : 0);
            if (cost >= best) continue;
            best = cost;
            request = new CasteOpening(uid, id, target, "CoverAdvance", shot, now);
        }
        if (!volley && request != null)
        {
            a.NextVolley = now + TimeSpan.FromSeconds(0.35);
            volley = FireOpening(request, a, now);
        }

        // A short Assault can arrive with the Warrior. Walking to cut
        // range instead gives the rifles time to isolate the first arrival.
        var screened = CanPressScreen(uid, brain, a, _xform.GetMoverCoordinates(uid), now);
        if (!warrior && !(screened && inReach && melee) &&
            TryCutAndEscape(uid, brain, a, target, gap, guns, now)) return true;
        // If a Ravager is within one stride of Assault and acid is
        // already on the way, initiate together instead of backing up
        // in full view until the Warrior has lost its entry reserve.
        if (warrior && inReach && approaching && volley && WoundFraction(uid) <= 0.18f &&
            _thresholds.TryGetIncapThreshold(uid, out var reserve) &&
            WoundFraction(uid) + IncomingRate(brain.IncomingHits, now) * 0.85f / reserve.Value.Float() < 0.58f &&
            TryCasteAction(uid, brain, target, "ActionXenoLunge"))
        {
            StartAttackManeuver(uid, brain, RunnerDecision.UsingCasteAbility);
            brain.PlanReason = "Lunge as the Ravager enters under covering fire";
            return true;
        }
        if (!screened && guns >= 2 && _thresholds.TryGetIncapThreshold(uid, out var threshold))
        {
            var max = MathF.Max(1, threshold.Value.Float());
            var hurt = _damage.GetTotalDamage(uid).Float() / max;
            var projected = hurt + IncomingRate(brain.IncomingHits, now) * 0.35f / max;
            // Do not launch a movement ability when the projected landing
            // would already cross the withdrawal threshold for this pass.
            if (hurt >= 0.3f || hurt - a.LaunchWounds >= 0.12f &&
                (projected >= 0.45f || projected - a.LaunchWounds >= 0.24f))
            {
                a.BreakApproach = true;
                a.NextSupport = now;
                brain.PlanReason = "Save enough health to clear the firing lane";
                return true;
            }
        }
        // The Warrior has to walk back from its victim. The volley may
        // miss, and the partner firing from the corner cannot body block
        // at the landing. Reserve enough for one punch and that walk.
        if (!screened && warrior && inReach && a.Strike != null && volley && !melee && guns >= 2 &&
            !HasComp<StunnedComponent>(target) && _thresholds.TryGetIncapThreshold(uid, out var hp))
        {
            var speed = Math.Max(1, Comp<MovementSpeedModifierComponent>(uid).CurrentSprintSpeed);
            var exposure = gap / speed + 0.55f;
            var rate = Math.Max(IncomingRate(brain.IncomingHits, now), guns * 90);
            if (_damage.GetTotalDamage(uid).Float() + rate * exposure > hp.Value.Float() * 0.78f)
            {
                a.BreakApproach = true;
                a.NextSupport = now;
                _steering.Unregister(uid);
                brain.PlanReason = "Preserve the walk back from the lunge";
                return true;
            }
        }
        if (!screened && guns >= 4 && !melee && (inReach || brain.TookHit) && !HasComp<StunnedComponent>(target))
        {
            if (approaching && volley)
            {
                // Keep moving back toward support for the fraction of a
                // second the Ravager still needs to get into Assault range.
                a.FocusUntil = now + TimeSpan.FromSeconds(0.25);
                brain.Decision = RunnerDecision.WaitingForBackup;
                brain.PlanReason = "Draw back until the Ravager can enter";
                Move(uid, _xform.GetMoverCoordinates(a.Nest.Value), 0.6f, immediate: true);
                return true;
            }
            a.BreakApproach = true;
            a.NextSupport = now;
            brain.PlanReason = "Break off before crossing unsupported rifle fire";
            return true;
        }
        if (!inReach || !volley && !melee && !(screened && approaching)) return false;
        if (warrior)
        {
            if (!TryCasteAction(uid, brain, target, "ActionXenoLunge")) return false;
            StartAttackManeuver(uid, brain, RunnerDecision.UsingCasteAbility);
        }
        else if (!Launch(uid, brain, target, offset, false)) return false;
        brain.PlanReason = volley ? "Close on the marine under allied acid fire" : "Join the melee attack";
        return true;
    }

    private bool FireOpening(CasteOpening request, CMUCasteCoordinationComponent a, TimeSpan now)
    {
        var mate = Comp<CMUCasteCoordinationComponent>(request.Partner);
        var other = Comp<CMURunnerCombatComponent>(request.Partner);
        Coordination?.Invoke(request, "Call");
        var previous = mate.NextCall;
        mate.NextCall = now + TimeSpan.FromSeconds(0.5);
        var volley = TryCasteAction(request.Partner, other, request.Target, request.Response);
        if (!volley) mate.NextCall = previous;
        else
        {
            mate.NextPeel = now + TimeSpan.FromSeconds(0.45);
            other.Decision = RunnerDecision.FollowingUp;
            other.PlanReason = request.Opener == "ScreenApproach"
                ? "Pressure the rifle covering the melee approach" : "Fire across the melee approach";
        }
        if (volley && request.Response == "ActionXenoAcidBall" && mate.ChargingBall != null)
        {
            mate.BallCall = request;
            volley = false;
        }
        else
        {
            if (volley && request.Opener != "ScreenApproach") a.EntrySupport = request.Response;
            Coordination?.Invoke(request, volley ? "Cast" : "Lost");
        }
        return volley;
    }

    // A rested gunner can visit a firing position while the other
    // attackers are recovering. Use the last report for routing only.
    // Never cast at a report or keep chasing when the target moves.
    private bool TrySortie(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates here, EntityCoordinates home, float wounds, TimeSpan now)
    {
        if (a.Sortie is not {} post) return false;
        var exposed = wounds > 0.30f || now >= a.SortieUntil ||
                      here.EntityId != post.EntityId || _flames.IsOnFire(uid);
        if (!exposed && now >= a.NextPeel)
        {
            EntityUid? target = null;
            string? attack = null;
            var nearest = 11f;
            var rifles = 0;
            foreach (var gun in _lookup.GetEntitiesInRange<MarineComponent>(_xform.ToMapCoordinates(here), 10))
            {
                if (!_mob.IsAlive(gun.Owner) || !CanHunt(uid, gun.Owner) ||
                    !_interaction.InRangeUnobstructed(uid, gun.Owner, 10)) continue;
                rifles++;
                var distance = Vector2.Distance(here.Position, _xform.GetMoverCoordinates(gun.Owner).Position);
                if (distance >= nearest) continue;
                var action = RangedResponse(uid, gun.Owner, distance);
                if (action == null && !brain.TookHit && rifles == 1 &&
                    !HasBallisticCover(_xform.GetMapCoordinates(uid), _xform.GetMapCoordinates(gun.Owner)))
                {
                    var spray = CoverAction(uid, gun.Owner, distance, true);
                    if (spray is "ActionXenoSprayAcid" or "ActionXenoSprayAcidPraetorian") action = spray;
                }
                if (action == null && TryComp<XenoScissorCutComponent>(uid, out var cut) &&
                    distance <= cut.Range && ReadyLeap(uid) != null && HasPounceLane(uid, gun.Owner) &&
                    ReadyAction(uid, "ActionXenoScissorCut") != null)
                    action = "ActionXenoScissorCut";
                // A fast spit can cover the exit after a glancing hit.
                // Never start a stationary charge under incoming fire.
                if (action == null || action == "ActionXenoAcidBall" && brain.TookHit) continue;
                nearest = distance;
                target = gun.Owner;
                attack = action;
            }
            if (target is {} enemy && attack != null &&
                (rifles <= 1 || attack is "ActionXenoSpit" or "ActionXenoSpitPraetorian" or "ActionXenoScissorCut") &&
                TryCasteAction(uid, brain, enemy, attack))
            {
                a.ReturnReport = _xform.GetMoverCoordinates(enemy);
                a.NextPeel = now + TimeSpan.FromSeconds(0.45);
                a.Sortie = a.EmptyPost = null;
                a.LastProgress = now;
                brain.Decision = RunnerDecision.HoldingFiringLane;
                brain.PlanReason = attack == "ActionXenoScissorCut" ?
                    "Cut from reach and keep Assault for the exit" :
                    "Fire from the flank while the other attackers heal";
                a.NextSupport = now + _time.TickPeriod;
                if (attack == "ActionXenoScissorCut")
                    ReturnToWeeds(uid, brain, a, here, home, now);
                else
                    Move(uid, home, 0.6f);
                return true;
            }
            exposed = rifles >= 3;
            // One short, reversible step around a blind corner. Stay inside
            // the original time budget and require a new sighting to fire.
            if (rifles == 0 && !brain.TookHit && wounds <= 0.20f && now >= a.AlarmUntil &&
                a.SortieSightline is {} sight && a.SortieUntil - now > TimeSpan.FromSeconds(0.45) &&
                Vector2.DistanceSquared(here.Position, post.Position) < 0.16f &&
                AvailableFighter(uid, a, a.Nest))
            {
                a.SortieSightline = null;
                var report = sight.Report;
                if (FindSortiePost(uid, a, here, home, ref report, sight.Reach, 2, false, now, true) is {} next)
                {
                    post = next;
                    a.Sortie = next;
                }
            }
        }
        if (exposed || brain.TookHit || Vector2.DistanceSquared(here.Position, post.Position) < 0.16f)
        {
            // A sighting can go stale en route. Avoid repeating a dry
            // peek or the same exposed corner on the next rotation.
            a.EmptyPost = post;
            a.AvoidPostUntil = now + TimeSpan.FromSeconds(9);
            a.Sortie = null;
            a.LastProgress = now;
            a.ReturnRoute = null;
            return false;
        }
        a.LastProgress = now;
        brain.Decision = RunnerDecision.Peeking;
        brain.PlanReason = "Round the corner to cover recovering attackers";
        Move(uid, post, 0.22f);
        return true;
    }

    private bool LaunchSortie(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates home, TimeSpan now, EntityCoordinates? reliefSite = null)
    {
        if (now < a.NextSortie || now < a.NextPeel || (reliefSite ?? a.ReturnReport) is not {} report ||
            report.EntityId != home.EntityId || IsArtillery(uid) || !TryComp<CMUCasteCombatComponent>(uid, out var kit) ||
            brain.TookHit || now < a.AlarmUntil || !AvailableFighter(uid, a, a.Nest) ||
            a.Opening != null || a.Escort != null || a.Strike != null || a.Finish != null ||
            WoundFraction(uid) > (reliefSite == null ? 0.20f : 0.27f) || _flames.IsOnFire(uid)) return false;
        a.NextSortie = now + TimeSpan.FromSeconds(0.6);
        var reach = 0f;
        var cutPass = kit.FiringDistance <= 0;
        var maxTravel = 9f;
        if (cutPass)
        {
            if (reliefSite == null || WoundFraction(uid) > 0.14f ||
                !TryComp<XenoScissorCutComponent>(uid, out var cut) ||
                !TryComp<XenoLeapComponent>(uid, out var leap) || ReadyLeap(uid) == null ||
                ReadyAction(uid, "ActionXenoScissorCut") == null ||
                !TryComp<XenoPlasmaComponent>(uid, out var plasma) ||
                !_supportPlasma.HasPlasma((uid, plasma), leap.PlasmaCost + 25)) return false;
            reach = cut.Range;
            maxTravel = Math.Min((float) leap.Range, 6f);
        }
        else
        {
            foreach (var (action, distance) in kit.Attacks)
                if (distance > reach && (IsVolley(action.Id) || reliefSite != null &&
                    action.Id is "ActionXenoSprayAcid" or "ActionXenoSprayAcidPraetorian") &&
                    ReadyAction(uid, action.Id) != null) reach = distance;
            if (reach < 4) return false;
        }
        var here = _xform.GetMoverCoordinates(uid);
        var post = FindSortiePost(uid, a, here, home, ref report, reach, maxTravel, cutPass, now);
        if (post == null) return false;
        if (HasComp<XenoRestingComponent>(uid))
        {
            LeaveRest(uid, brain);
            if (HasComp<XenoRestingComponent>(uid)) return false;
        }
        a.Sortie = post;
        a.SortieSightline = cutPass ? null : (report, reach);
        a.SortieUntil = now + TimeSpan.FromSeconds(2.6);
        a.NextSortie = now + TimeSpan.FromSeconds(3);
        a.ReadyAtNest = false;
        a.ReturnRoute = null;
        return TrySortie(uid, brain, a, here, home, WoundFraction(uid), now);
    }

    private EntityCoordinates? FindSortiePost(EntityUid uid, CMUCasteCoordinationComponent a,
        EntityCoordinates here, EntityCoordinates home, ref EntityCoordinates report,
        float reach, float maxTravel, bool cutPass, TimeSpan now, bool sidestep = false)
    {
        var (layer, mask) = _physics.GetHardCollision(uid);
        // Prefer the latest allied contact to a stale personal sighting.
        var latest = now - TimeSpan.FromSeconds(5);
        var origin = _xform.ToMapCoordinates(here);
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(origin, 9))
        {
            if (!SharedRally(ally.Comp.Nest, a.Nest) || !_coordinationHive.FromSameHive(uid, ally.Owner)) continue;
            foreach (var (_, at, seen) in ally.Comp.RecentRifles)
            {
                if (seen <= latest || at.MapId != origin.MapId) continue;
                latest = seen;
                report = _xform.ToCoordinates(here.EntityId, at);
            }
        }
        // Price the return through the corner that just drove a teammate
        // back. Use one recent observation per rifle, not hidden positions.
        var lanes = new Dictionary<EntityUid, (MapCoordinates At, TimeSpan Seen)>();
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(origin, 9))
        {
            if (!SharedRally(ally.Comp.Nest, a.Nest) || !_coordinationHive.FromSameHive(uid, ally.Owner)) continue;
            foreach (var (shooter, point, seen) in ally.Comp.RecentRifles)
                if (point.MapId == origin.MapId && now - seen < TimeSpan.FromSeconds(4) &&
                    (!lanes.TryGetValue(shooter, out var known) || known.Seen < seen))
                    lanes[shooter] = (point, seen);
        }
        var goal = _xform.ToMapCoordinates(report);
        var best = float.PositiveInfinity;
        EntityCoordinates? post = null;
        var initial = Vector2.Distance(here.Position, report.Position);
        var injured = WoundFraction(uid) > 0.20f;
        var posts = NearbyPosts(uid, here);
        foreach (var (cell, travel) in ReachableFloor(here, layer, mask))
        {
            var at = cell.Coordinates;
            var distance = Vector2.Distance(at.Position, report.Position);
            if (travel > maxTravel || distance < (cutPass ? 2.5f : 3.5f) ||
                Vector2.DistanceSquared(at.Position, home.Position) > 81 ||
                Vector2.DistanceSquared(at.Position, here.Position) < 0.36f) continue;
            var score = travel + MathF.Abs(distance - reach + 1) * 0.5f;
            if (a.EmptyPost is {} failed && now < a.AvoidPostUntil)
            {
                var separation = Vector2.Distance(at.Position, failed.Position);
                if (separation < 1.25f) continue;
                score += Math.Max(0, 3 - separation);
            }
            var world = _xform.ToMapCoordinates(at);
            if (score >= best) continue;
            // If the contact is beyond the local search, scout just
            // inside the edge of cover and check for a closer target.
            var covered = HasBallisticCover(goal, world);
            if (distance > reach || covered)
            {
                if (sidestep || cutPass || initial - distance < 3 || travel > 7 || distance < 5 || !covered) continue;
                score = 18 + distance + travel * 0.3f;
            }
            score += Crowding(posts, at.Position);
            var exposed = 0;
            foreach (var (rifle, seen) in lanes.Values)
            {
                if (!rifle.InRange(world, 10) || HasBallisticCover(rifle, world)) continue;
                score += 3;
                if (now - seen < TimeSpan.FromSeconds(2.5)) exposed++;
            }
            if (exposed >= 3 || exposed >= 2 && injured) continue;
            if (score >= best || (cutPass || sidestep) && !ClearReturnStep(uid, here, at, layer, mask)) continue;
            best = score;
            post = at;
        }
        return post;
    }

    // Cover the recovery interval from connected friendly weeds. Pick a
    // short peek toward a sighting, but only fire at a newly visible marine.
    private bool TryPressureFromWeeds(EntityUid uid, CMURunnerCombatComponent brain, CMUCasteCoordinationComponent a,
        EntityCoordinates here, EntityCoordinates home, float wounds, bool onWeeds, TimeSpan now)
    {
        if (!TryComp<CMUCasteCombatComponent>(uid, out var kit) || kit.FiringDistance <= 0 ||
            a.Builder || !AvailableFighter(uid, a, a.Nest) || _flames.IsOnFire(uid) ||
            brain.TookHit || wounds > 0.26f || !onWeeds && (a.Peek == null || now >= a.PeekUntil) || now < a.AlarmUntil ||
            Vector2.DistanceSquared(here.Position, home.Position) > 25)
        {
            a.Peek = null;
            return false;
        }
        if (a.NextPeel <= now && now - a.Departed > TimeSpan.FromSeconds(0.5))
        {
            if (a.ReadyAtNest && now >= a.NextScreen && !HasComp<XenoRestingComponent>(uid))
            {
                a.NextScreen = now + TimeSpan.FromSeconds(0.2);
                if (ScreenApproach(uid, a, now)) return true;
            }
            EntityUid? contact = null;
            string? shot = null;
            var best = float.MaxValue;
            foreach (var enemy in _lookup.GetEntitiesInRange<MarineComponent>(_xform.GetMapCoordinates(uid), 10))
            {
                var id = enemy.Owner;
                if (!_mob.IsAlive(id) || !CanHunt(uid, id) || !_interaction.InRangeUnobstructed(uid, id, 10)) continue;
                var gap = Vector2.Distance(_xform.GetWorldPosition(uid), _xform.GetWorldPosition(id));
                if (gap >= best || RangedResponse(uid, id, gap) is not {} action) continue;
                best = gap;
                shot = action;
                contact = id;
            }
            if (contact is {} marine && shot != null)
            {
                LeaveRest(uid, brain);
                if (brain.RestingInCover) return true;
                a.NextPeel = now + TimeSpan.FromSeconds(0.45);
                if (TryCasteAction(uid, brain, marine, shot))
                {
                    a.Peek = null;
                    a.ReturnReport = _xform.GetMoverCoordinates(marine);
                    brain.Decision = RunnerDecision.HoldingFiringLane;
                    brain.PlanReason = "Cover recovering attackers from the weeds";
                    a.LastProgress = now;
                    Move(uid, home, 0.6f, immediate: true);
                    return true;
                }
            }
        }
        if (a.Peek != null && now >= a.PeekUntil) a.Peek = null;
        var patrol = wounds <= 0.12f && !IsArtillery(uid) && now - a.Departed > TimeSpan.FromSeconds(2);
        if (!patrol && a.Peek == null && a.ReadyAtNest && now >= a.NextPeek && a.ReturnReport is {} site &&
            site.EntityId == here.EntityId && HasBallisticCover(_xform.ToMapCoordinates(site), _xform.ToMapCoordinates(here)))
        {
            a.NextPeek = now + TimeSpan.FromSeconds(2.5);
            var range = 0f;
            foreach (var (action, reach) in kit.Attacks)
                if (IsVolley(action.Id) && reach > range && ReadyAction(uid, action.Id) != null) range = reach;
            if (range <= 0) return false;
            var (layer, mask) = _physics.GetHardCollision(uid);
            var cost = float.MaxValue;
            var posts = NearbyPosts(uid, here);
            foreach (var (poly, travel) in ReachableFloor(here, layer, mask))
            {
                var point = poly.Coordinates;
                var distance = Vector2.Distance(point.Position, site.Position);
                var score = travel + Crowding(posts, point.Position);
                if (travel > 4 || distance < 3 || distance > range || score >= cost ||
                    Vector2.DistanceSquared(point.Position, here.Position) < 0.36f ||
                    Vector2.DistanceSquared(point.Position, home.Position) > 20 ||
                    _weeds.GetWeedsOnFloor(point) is not {} weed || !_coordinationHive.FromSameHive(uid, weed) ||
                    HasBallisticCover(_xform.ToMapCoordinates(site), _xform.ToMapCoordinates(point)) ||
                    !_steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(point))) continue;
                a.Peek = point;
                cost = score;
            }
            if (a.Peek != null)
            {
                a.PeekUntil = now + TimeSpan.FromSeconds(1.1);
                a.ReadyAtNest = false;
                a.LastProgress = now;
            }
        }
        if (a.Peek is not {} peek) return false;
        brain.Decision = RunnerDecision.Peeking;
        brain.PlanReason = onWeeds ? "Check the last firing lane from the weed edge" :
            "Cover the rotation with a short peek beyond the weeds";
        Move(uid, peek, 0.25f, immediate: true);
        return true;
    }

    // Measure displacement independently of the local corner correction.
    // A failed correction should change the pair's approach, not reset it.
    // The mouth of a passage can be narrower than the lateral step. Walk
    // back along the best reachable side route to its first clear bend.
    private EntityCoordinates? DetourBend(EntityUid uid, EntityCoordinates here, EntityCoordinates report,
        Vector2 side, int layer, int mask)
    {
        var parents = new Dictionary<PathPoly, PathPoly>();
        var target = _xform.ToMapCoordinates(report);
        var floor = ReachableFloor(here, layer, mask, parents, report.Position, target, 3);
        PathPoly? best = null;
        var score = float.MaxValue;
        foreach (var (cell, cost) in floor)
        {
            var pos = cell.Coordinates.Position;
            if (cost > 16 || Math.Abs(Vector2.Dot(pos - here.Position, side)) < 2.5f) continue;
            var value = cost * 0.45f + Vector2.Distance(pos, report.Position);
            if (value >= score) continue;
            score = value;
            best = cell;
        }
        while (best != null)
        {
            var step = best.Coordinates;
            if (Vector2.DistanceSquared(step.Position, here.Position) > 0.09f &&
                ClearReturnStep(uid, here, step, layer, mask)) return step;
            best = parents.GetValueOrDefault(best);
        }
        return null;
    }

    private bool TryAlternateLane(EntityUid uid, CMURunnerCombatComponent brain, CasteStrike strike,
        EntityCoordinates here, TimeSpan now)
    {
        if (strike.Focus is {} contact)
        {
            var following = strike.BlockedContact == contact && strike.Detour != null && now < strike.DetourUntil;
            if (brain.TookHit || brain.Disengaging || HasComp<StunnedComponent>(uid) ||
                HasComp<XenoRestingComponent>(uid) || TerminatingOrDeleted(contact) ||
                _interaction.InRangeUnobstructed(uid, contact, 4) || CanFireFromHere(uid, contact) ||
                !following && brain.Decision != RunnerDecision.Closing)
            {
                if (uid == strike.Lead)
                {
                    strike.ProgressAt = now;
                    strike.ProgressPoint = here.Position;
                    strike.Detour = null;
                    strike.BlockedContact = null;
                }
                return false;
            }
            if (!following && uid != strike.Lead) return false;
            if (!following) strike.Detour = null;
        }
        if (uid == strike.Lead)
        {
            var arrival = strike.Focus == null ? 0.64f : 0.09f;
            if (Vector2.DistanceSquared(here.Position, strike.ProgressPoint) >= 1.44f ||
                strike.Detour is {} turn && Vector2.DistanceSquared(here.Position, turn.Position) < arrival)
            {
                strike.ProgressPoint = here.Position;
                strike.ProgressAt = now;
                if (strike.Detour is {} end && Vector2.DistanceSquared(here.Position, end.Position) < arrival)
                    strike.Detour = null;
            }
            if (now >= strike.NextDetour && now - strike.ProgressAt >= TimeSpan.FromSeconds(1.1))
            {
                strike.NextDetour = now + TimeSpan.FromSeconds(1.6);
                var report = strike.Report;
                var direction = Bearing(report.Position - here.Position);
                var side = new Vector2(-direction.Y, direction.X);
                var (layer, mask) = _physics.GetHardCollision(uid);
                var cost = float.MaxValue;
                var previous = strike.Detour;
                foreach (var (poly, travel) in ReachableFloor(here, layer, mask))
                {
                    var point = poly.Coordinates;
                    var delta = point.Position - here.Position;
                    if (travel > 9 || MathF.Abs(Vector2.Dot(delta, side)) < 2.5f ||
                        previous is {} old && Vector2.DistanceSquared(point.Position, old.Position) < 9) continue;
                    var score = travel * 0.55f + Vector2.Distance(point.Position, report.Position);
                    if (score >= cost) continue;
                    if (strike.Focus != null && (travel > 5 || !ClearReturnStep(uid, here, point, layer, mask))) continue;
                    if (HasBallisticCover(_xform.ToMapCoordinates(report), _xform.ToMapCoordinates(point))) score += 6;
                    if (!_steering.CanMoveStraightTo(uid, _xform.ToMapCoordinates(point))) score += 3;
                    if (score >= cost) continue;
                    strike.Detour = point;
                    cost = score;
                }
                if (strike.Focus != null && strike.Detour == null)
                    strike.Detour = DetourBend(uid, here, report, side, layer, mask);
                strike.BlockedContact = strike.Focus;
                strike.DetourUntil = now + TimeSpan.FromSeconds(strike.Focus == null ? 2.5 : 1.25);
            }
        }
        if (strike.Detour is not {} goal || now >= strike.DetourUntil) return false;
        if (strike.Focus != null)
        {
            if (Vector2.DistanceSquared(goal.Position, here.Position) <= 0.09f) return false;
            var (layer, mask) = _physics.GetHardCollision(uid);
            if (!ClearReturnStep(uid, here, goal, layer, mask)) return false;
        }
        brain.Decision = RunnerDecision.Flanking;
        brain.PlanReason = "Change approach around a blocked entrance";
        Move(uid, goal, strike.Focus == null ? 0.55f : 0.15f, immediate: true);
        return true;
    }
}
