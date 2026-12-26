using System.Numerics;
using Content.Shared._RMC14.Xenonids.Hive;
using Content.Shared._RMC14.Xenonids.Leap;
using Content.Shared._RMC14.Xenonids.ScissorCut;
using Content.Shared.DoAfter;
using Content.Shared.Stunnable;
using Robust.Shared.Map;
using Robust.Shared.Player;

namespace Content.Server.CMU14.Xenomorphs.Runner;

// Enabled for Deep Shaft packs and explicit admin deployments.
[RegisterComponent]
public sealed partial class CMUCasteCoordinationComponent : Component
{
    public CasteOpening? Opening;
    public EntityCoordinates? RecoverySearch;
    public EntityUid? Nest;
    public bool ReadyAtNest;
    public int KnownOpposition;
    public CasteStrike? Strike;
    public CastePincer? Pincer;
    public TimeSpan NextPincer, NextScreen;
    public CasteFinish? Finish;
    public TimeSpan NextFinish, NextIsolationCheck, NextAura, HoldAuraUntil, LastMoved;
    public Vector2 LastStep;
    public readonly List<EntityCoordinates> Trail = new();
    public CasteReturnRoute? ReturnRoute;
    public readonly List<(EntityUid Shooter, MapCoordinates At, TimeSpan Seen)> RecentRifles = new(4);
    public TimeSpan NextRally, NextRotation;
    public EntityUid? NestAttacker;
    public EntityCoordinates? AttackOrigin;
    public TimeSpan AlarmUntil, LastRifleHit, NextShelter;
    public EntityCoordinates? Shelter;
    public EntityCoordinates? CornerStep;
    public TimeSpan CornerUntil, CheckIdle;
    public float LaunchWounds, ExitWounds, ExitCost;
    public bool ShortPass, RecoverFully;
    public TimeSpan NextExitLeap;
    public EntityUid? Covering, Relieving;
    public CasteEscort? Guarding, Escort;
    public TimeSpan NextCover;
    public TimeSpan CoveredAt, ReliefAt;
    public EntityUid? PushTarget;
    public TimeSpan PushUntil, NextPush;
    public EntityCoordinates? PushReport;
    public EntityCoordinates? ReturnReport;
    public TimeSpan FindNestAt, NextSupport, NextWall, NextPlant, NextPeel;
    public bool Builder, Withdrawing;
    public int PassContacts;
    public TimeSpan LastContact, Departed, LastProgress;
    public float BestDistance;
    public EntityCoordinates? WallSite;
    public Vector2 Front;
    public TimeSpan FrontUntil;
    public EntityCoordinates? ColdCorner;
    public TimeSpan ReconsiderCorner;
    public TimeSpan NextReview, FocusUntil, NextBreak;
    public EntityUid? SplitFrom, SplitTo;
    public readonly Dictionary<EntityUid, int> Pressure = new();
    public readonly List<MapCoordinates> FiringLanes = new();
    public TimeSpan NextCall;
    public bool OfferVolley, VolleyHit;
    public TimeSpan NextAssault;
    public EntityUid? VolleyTarget;
    public string? VolleyAction;
    public string? EntrySupport;
    public EntityUid? ChargingBall;
    public CasteOpening? BallCall;
    public TimeSpan VolleyUntil, NextVolley, NextPeek, PeekUntil;
    public EntityCoordinates? Peek;
    public bool BreakApproach;
    public TimeSpan NextDistress;
    public TimeSpan? WaitingSince;
    public Vector2 WaitPosition;
}

public sealed record CasteFinish(EntityUid First, EntityUid Second, EntityUid Target, TimeSpan Deadline);

// A strike shares a last report, not a live view of unseen marines.
public sealed class CasteStrike(EntityUid lead, EntityUid wing, EntityCoordinates report, TimeSpan started)
{
    public readonly EntityUid Lead = lead, Wing = wing;
    public readonly TimeSpan Started = started;
    public EntityCoordinates Report = report;
    public EntityUid? Focus;
    public TimeSpan Seen, NextReview;
    public TimeSpan NextAngle, AngleUntil, NextFiringPoint, StageUntil;
    public EntityCoordinates? FiringPoint;
    public readonly Queue<EntityCoordinates> Approach = new();
    public EntityCoordinates? FlankTarget;
    public bool Staged;
    public EntityCoordinates? Detour;
    public EntityUid? BlockedContact;
    public CasteAssault? Assault;
    public CasteBombard? Screen;
    public TimeSpan NextDetour, DetourUntil;
    public Vector2 ProgressPoint;
    public TimeSpan ProgressAt;
    public bool Broken;
    public EntityUid Partner(EntityUid uid) => Lead == uid ? Wing : Lead;
}

public sealed record CasteOpening(EntityUid Caller, EntityUid Partner, EntityUid Target,
    string Opener, string Response, TimeSpan Issued);

public sealed partial class CMURunnerCombatSystem
{
    [Dependency] private SharedXenoHiveSystem _coordinationHive = default!;

    // Replay telemetry, emitted only by the server at the decision or action tick.
    public event Action<CasteOpening, string>? Coordination;
    public event Action<EntityUid, EntityUid, string>? AbilityUsed;

    private void CallPartner(EntityUid uid, EntityUid target, string action)
    {
        if (action is not ("UnderFire" or "Claw"))
            AbilityUsed?.Invoke(uid, target, action);
        var now = _time.CurTime;
        if (action is "ActionXenoLunge" or "ActionXenoAssault" &&
            TryComp<CMUCasteCoordinationComponent>(uid, out var entering) && entering.Nest != null)
            entering.FocusUntil = now + TimeSpan.FromSeconds(0.55);
        if (action is "ActionXenoSpit" or "ActionXenoSpitPraetorian" or "ActionXenoAcidBall" or
            "ActionXenoSprayAcidPraetorian" or "ActionXenoSprayAcid" &&
            TryComp<CMUCasteCoordinationComponent>(uid, out var shooter))
        {
            shooter.VolleyTarget = target;
            shooter.VolleyAction = action;
            shooter.VolleyHit = false;
            // An ordinary rally from healing can coincide with another
            // pair's rotation. Check both ends of the call on the next tick.
            shooter.OfferVolley = shooter.Nest != null;
            shooter.VolleyUntil = now + TimeSpan.FromSeconds(0.75);
        }
        if (action is not ("ActionXenoLeap" or "ActionXenoHeadbutt" or "ActionXenoTailSweep" or
            "ActionXenoBoneChips" or "ActionXenoKnockdown" or "UnderFire" or "ActionXenoAssault" or
            "ActionXenoTailStab" or "ActionXenoTailSlam" or "ActionXenoLunge" or "ActionXenoPunch" or
            "ActionXenoScissorCut" or "ActionXenoAcidBall" or "ActionXenoSpit" or "ActionXenoSpitPraetorian" or "Claw") ||
            !TryComp<CMUCasteCoordinationComponent>(uid, out var caller) ||
            caller.NextCall > now || caller.Opening != null || caller.Finish != null || caller.Guarding != null ||
            caller.Withdrawing || HasComp<ActorComponent>(uid) ||
            !_mob.IsAlive(uid) || TerminatingOrDeleted(target) || !_mob.IsAlive(target))
            return;

        if (action == "UnderFire")
        {
            if (now < caller.NextDistress || !_interaction.InRangeUnobstructed(uid, target, 10))
                return;
            caller.NextDistress = now + TimeSpan.FromSeconds(0.5);
        }

        // One nearby ally can accept. Prefer another caste, an existing
        // contact and an action already in reach over a long approach.
        var closeSupport = action is "Claw" or "ActionXenoTailStab" or "ActionXenoTailSlam";
        var best = float.PositiveInfinity;
        CasteOpening? call = null;
        foreach (var ally in _lookup.GetEntitiesInRange<CMUCasteCoordinationComponent>(_xform.GetMapCoordinates(uid), 8f))
        {
            var other = ally.Owner;
            if (uid == other || ally.Comp.Withdrawing || ally.Comp.Guarding != null || ally.Comp.Builder || ally.Comp.Finish != null || ally.Comp.Opening != null || ally.Comp.NextCall > now ||
                !_mob.IsAlive(other) || HasComp<ActorComponent>(other) || HasComp<XenoLeapingComponent>(other) ||
                HasComp<ActiveDoAfterComponent>(other) || !_coordinationHive.FromSameHive(uid, other) ||
                !TryComp<CMURunnerCombatComponent>(other, out var brain) ||
                brain.Disengaging || brain.EscapePoint != null || !CanHunt(other, target) ||
                !_interaction.InRangeUnobstructed(other, target, 7))
                continue;

            var gap = Vector2.Distance(_xform.GetWorldPosition(other), _xform.GetWorldPosition(target));
            if (closeSupport && (gap > 3.2f || brain.Target != target))
                continue;
            var response = ResponseFor(other, target, action, gap);
            // Keep a second identical interrupt available for the next
            // marine. A different follow-up can still exploit the landing.
            if (action is "ActionXenoLunge" or "ActionXenoAssault" && response != null &&
                response == caller.EntrySupport) continue;
            // A partner already closing on this target can follow through
            // within the current swing. Never hold movement or reserve a
            // cooldown while waiting to come into reach.
            if (response == null && brain.Target == target && gap <= 3.2f &&
                _melee.TryGetWeapon(other, out _, out var weapon) &&
                weapon.NextAttack < now + TimeSpan.FromSeconds(0.4))
                response = "Claw";
            if (response == null || response == "ActionXenoLunge" && caller.Strike != ally.Comp.Strike)
                continue;
            var combo = action == "ActionXenoLunge" && response == "ActionXenoScissorCut" ||
                        action == "ActionXenoScissorCut" && response == "ActionXenoLunge";
            var score = gap - (combo ? 5 : 0) + (caller.Strike != null && caller.Strike == ally.Comp.Strike ? -2 : 0) + (brain.Target == target ? 0 : 1.5f) +
                (MetaData(uid).EntityPrototype == MetaData(other).EntityPrototype ? 2 : 0);
            if (score >= best)
                continue;
            best = score;
            call = new CasteOpening(uid, other, target, action, response, now);
        }

        if (call == null)
            return;

        caller.NextCall = now + TimeSpan.FromSeconds(0.75);
        Comp<CMUCasteCoordinationComponent>(call.Partner).Opening = call;
        Coordination?.Invoke(call, "Call");
    }

    private string? ResponseFor(EntityUid uid, EntityUid target, string opener, float gap)
    {
        var pinned = HasComp<StunnedComponent>(target);
        if (gap <= 1.5f && ReadyAction(uid, "ActionXenoPunch") != null)
            return "ActionXenoPunch";
        if (TryComp<XenoScissorCutComponent>(uid, out var cut) &&
            gap <= (opener == "ActionXenoLunge" ? cut.Range : 2.5f) && HasPounceLane(uid, target) &&
            ReadyAction(uid, "ActionXenoScissorCut") != null)
            return "ActionXenoScissorCut";
        // A cut can open a Lunge only for the paired Warrior. Recheck
        // the strike at execution, including the caller's withdrawal.
        if (opener == "ActionXenoScissorCut" && gap is > 1.5f and <= 4 &&
            TryComp<CMUCasteCoordinationComponent>(uid, out var a) && a.Nest != null &&
            a.Strike is { Broken: false } pair && HasBackup(uid, pair) &&
            TryComp<CMUCasteCoordinationComponent>(pair.Partner(uid), out var wing) &&
            wing.ContactTarget == target && _time.CurTime - wing.LastContact < TimeSpan.FromSeconds(0.45) &&
            HasComp<XenoScissorCutComponent>(pair.Partner(uid)) &&
            !a.BreakApproach && !wing.BreakApproach && WoundFraction(uid) < 0.3f &&
            ReadyAction(uid, "ActionXenoLunge") != null && HasPounceLane(uid, target))
            return "ActionXenoLunge";
        if (gap > 1.5f && !IsRunner(uid) && RangedResponse(uid, target, gap) is {} response)
            return response;
        // Prefer a targeted, ready swing to a tail that shares its
        // cooldown and can be intercepted by another body.
        if (Comp<CMURunnerCombatComponent>(uid).Target == target &&
            _melee.TryGetWeapon(uid, out _, out var ready) && ready.NextAttack <= _time.CurTime &&
            gap <= _range.GetUserLightAttackRange(uid, target, ready)) return "Claw";
        // Don't knock a marine away from a pounce or spend a second stun on a pin.
        if (gap <= 2.3f && _melee.TryGetWeapon(uid, out _, out var weapon) && weapon.NextAttack <= _time.CurTime)
        {
            if (ReadyAction(uid, "ActionXenoTailSlam") != null)
                return "ActionXenoTailSlam";
            if (ReadyAction(uid, "ActionXenoTailStab") != null)
                return "ActionXenoTailStab";
        }
        if (gap <= 1.5f && !pinned && opener != "ActionXenoTailSweep" && ReadyAction(uid, "ActionXenoTailSweep") != null)
            return "ActionXenoTailSweep";
        if (gap <= 3.5f && !pinned && opener is ("ActionXenoBoneChips" or "UnderFire") && ReadyAction(uid, "ActionXenoHeadbutt") != null)
            return "ActionXenoHeadbutt";
        if (gap > 2 && gap <= 7 && IsRunner(uid))
        {
            if (!pinned && opener is ("ActionXenoHeadbutt" or "UnderFire") && TryComp<XenoLeapComponent>(uid, out var leap) &&
                gap <= (float) leap.Range && ReadyLeap(uid) != null && HasPounceLane(uid, target))
                return "ActionXenoLeap";
            if (opener != "ActionXenoBoneChips" && ReadyAction(uid, "ActionXenoBoneChips") != null)
                return "ActionXenoBoneChips";
        }
        return null;
    }

    private bool RespondToOpening(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent ally, CasteOpening call, TimeSpan now)
    {
        // No actor is held waiting for a combo. The original evaluator runs
        // immediately if line of sight, cooldown, range or the opportunity changes.
        ally.Opening = null;
        var target = call.Target;
        if (now - call.Issued > TimeSpan.FromSeconds(0.45) || TerminatingOrDeleted(target) ||
            TerminatingOrDeleted(call.Caller) || !_coordinationHive.FromSameHive(call.Caller, uid) ||
            !_mob.IsAlive(target) || !CanHunt(uid, target) || HasComp<StunnedComponent>(uid) ||
            HasComp<XenoLeapingComponent>(uid) || HasComp<ActiveDoAfterComponent>(uid) ||
            brain.Disengaging || brain.EscapePoint != null || !_interaction.InRangeUnobstructed(uid, target, 7))
            return Cancel();

        var offset = _xform.GetWorldPosition(uid) - _xform.GetWorldPosition(target);
        if (call.Response == "Claw")
        {
            if (brain.Target != target || !_melee.TryGetWeapon(uid, out _, out var claw))
                return Cancel();
            if (claw.NextAttack > now || offset.Length() > _range.GetUserLightAttackRange(uid, target, claw))
            {
                ally.Opening = call;
                return false;
            }
        }
        else if (call.Response == "ActionXenoLunge" &&
                 (ally.Strike?.Partner(uid) != call.Caller || ally.Withdrawing || ally.Guarding != null) ||
                 ResponseFor(uid, target, call.Opener, offset.Length()) != call.Response)
            return Cancel();

        // Guard against recursively calling for more responders during PerformAction.
        var prior = ally.NextCall;
        ally.NextCall = now + TimeSpan.FromSeconds(0.75);
        bool performed;
        if (call.Response == "Claw")
        {
            var before = brain.DamageEvents;
            if (_melee.TryGetWeapon(uid, out var weaponId, out var weapon))
                Slash(uid, brain, target, weaponId, weapon);
            performed = brain.DamageEvents > before;
        }
        else
            performed = call.Response == "ActionXenoLeap"
                ? Launch(uid, brain, target, offset, false)
                : TryCasteAction(uid, brain, target, call.Response);
        if (!performed)
        {
            ally.NextCall = prior;
            return Cancel();
        }

        if (call.Response == "ActionXenoLunge")
        {
            brain.Target = target;
            StartAttackManeuver(uid, brain, RunnerDecision.UsingCasteAbility);
        }
        else if (call.Response != "ActionXenoLeap")
            brain.Decision = RunnerDecision.FollowingUp;
        brain.PlanReason = call.Opener == "UnderFire"
            ? "Interrupt the rifle shooting a hive mate"
            : "Follow up an allied attack while the marine is exposed";
        brain.NextThink = now + _time.TickPeriod;
        if (call.Response == "ActionXenoAcidBall" && ally.ChargingBall != null)
            ally.BallCall = call;
        else
            Coordination?.Invoke(call, "Cast");
        return true;

        bool Cancel()
        {
            Coordination?.Invoke(call, "Lost");
            return false;
        }
    }

    private void ReviewCoverWait(EntityUid uid, CMURunnerCombatComponent brain,
        CMUCasteCoordinationComponent ally, TimeSpan now)
    {
        var position = _xform.GetWorldPosition(uid);
        if (brain.Decision is not (RunnerDecision.AmbushingCorner or RunnerDecision.HoldingCover or RunnerDecision.WaitingForOpening)
            || brain.LastSeen is not {} last || brain.RestingInCover || brain.EscapePoint != null ||
            brain.Target is not {} target || TerminatingOrDeleted(target) ||
            Vector2.DistanceSquared(position, ally.WaitPosition) > 0.25f)
        {
            ally.WaitingSince = null;
            ally.WaitPosition = position;
            return;
        }
        ally.WaitingSince ??= now;
        if ((now - ally.WaitingSince.Value).TotalSeconds < 0.9 || (now - brain.SeenAt).TotalSeconds < 0.8 ||
            _interaction.InRangeUnobstructed(uid, target, 12))
            return;

        // A stationary blind corner has gone cold. Use native search on the
        // last observed position, without consulting the hidden marine's route.
        if (brain.Ambush is {} failed)
        {
            // A glimpse through the doorway can reacquire the same pair
            // immediately. Don't let that restart the identical pull.
            ally.ColdCorner = failed.Corner;
            ally.ReconsiderCorner = now + TimeSpan.FromSeconds(6);
            brain.NextAmbush = now + TimeSpan.FromSeconds(2);
        }
        StopAmbush(uid, brain);
        brain.Target = null;
        brain.SupportingMarine = null;
        brain.SearchOrigin = last;
        brain.SearchGoal = null;
        brain.PlanReason = "Lost contact at the corner. Search the last sighting";
        brain.NextThink = now;
        ally.WaitingSince = null;
    }
}
