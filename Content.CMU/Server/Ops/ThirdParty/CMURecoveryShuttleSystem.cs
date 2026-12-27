using Content.Server.Chat.Managers;
using Robust.Shared.Player;
using Content.Server._RMC14.Dropship;
using System.Numerics;
using Content.Server.CMU14.Fob;
using Content.Server.Shuttles.Events;
using Content.Shared._RMC14.Dropship;
using Content.Shared._RMC14.Rules;
using Content.Shared.Buckle;
using Content.Shared.Buckle.Components;
using Content.Shared.CMU14.Dropship.TacticalLand;
using Content.Shared.CMU14.Ops;
using Content.Shared.CMU14.Round;
using Content.Shared.CMU14.Threats;
using Content.Shared.Doors;
using Content.Shared.Doors.Components;
using Content.Shared.GameTicking;
using Content.Shared.Interaction;
using Content.Shared.Mobs.Components;
using Content.Shared.Mobs.Systems;
using Content.Shared.Popups;
using Content.Shared.Shuttles.Components;
using Content.Shared.UserInterface;
using Content.Shared.Verbs;
using Robust.Shared.Containers;
using Robust.Shared.Map;
using Robust.Shared.Random;
using Robust.Shared.Timing;
using Robust.Shared.Utility;

namespace Content.Server.CMU14.Ops.ThirdParty;

public enum RecoveryPhase : byte { Inbound, Boarding, Returning, Complete }

[RegisterComponent]
public sealed partial class CMURecoveryShuttleComponent : Component
{
    public EntityUid Caller;
    public EntityUid LandingZone;
    public EntityUid ReturnPad;
    public EntityUid Console;
    public EntityUid Seat;
    public RecoveryPhase Phase;
    public TimeSpan Departure;
    public TimeSpan RetryAt;
    public bool Boarded;
}

[RegisterComponent]
public sealed partial class CMURecoveryHatchComponent : Component;

public sealed partial class CMURecoveryShuttleSystem : EntitySystem
{
    [Dependency] private IChatManager _chat = default!;
    [Dependency] private SharedContainerSystem _containers = default!;
    [Dependency] private SharedBuckleSystem _buckle = default!;
    [Dependency] private DropshipSystem _dropship = default!;
    [Dependency] private CMUFobEquipmentSystem _roofs = default!;
    [Dependency] private SharedInteractionSystem _interaction = default!;
    [Dependency] private MobStateSystem _mob = default!;
    [Dependency] private RMCPlanetSystem _planet = default!;
    [Dependency] private SharedPopupSystem _popup = default!;
    [Dependency] private IRobustRandom _random = default!;
    [Dependency] private IGameTiming _timing = default!;
    [Dependency] private SharedTransformSystem _transform = default!;
    [Dependency] private ThirdPartySystem _parties = default!;
    private readonly HashSet<string> _dispatched = new();

    public override void Initialize()
    {
        SubscribeLocalEvent<RoundRestartCleanupEvent>(_ => _dispatched.Clear());
        SubscribeLocalEvent<CMURecoveryCallerComponent, GetVerbsEvent<Verb>>(OnCallVerbs);
        SubscribeLocalEvent<CMURecoveryHatchComponent, GetVerbsEvent<Verb>>(OnBoardVerbs);
        SubscribeLocalEvent<CMURecoveryHatchComponent, BeforeDoorOpenedEvent>((_, _, args) => args.Cancel());
        SubscribeLocalEvent<CMURecoveryShuttleComponent, FTLCompletedEvent>(OnArrival);
        SubscribeLocalEvent<CMURecoveryShuttleComponent, FTLStartedEvent>(OnTakeoff);
    }

    private bool Free(EntityUid user) =>
        _mob.IsAlive(user) && !_containers.IsEntityInContainer(user) && CompOrNull<BuckleComponent>(user)?.BuckledTo == null;

    private void OnCallVerbs(Entity<CMURecoveryCallerComponent> ent, ref GetVerbsEvent<Verb> args)
    {
        if (args.User != ent.Owner || !args.CanInteract || _dispatched.Contains(ent.Comp.Faction))
            return;
        args.Verbs.Add(new Verb
        {
            Text = Loc.GetString("cmu-recovery-request"),
            ConfirmationPopup = true,
            Act = () =>
            {
                if (!Free(ent) || _dispatched.Contains(ent.Comp.Faction) || _parties.ReinforcementsBlocked(ent))
                    return;
                var xform = Transform(ent);
                if (!_planet.IsOnPlanetLevel(xform) || xform.GridUid == null || _roofs.IsUnderRoof(ent))
                {
                    _popup.PopupEntity(Loc.GetString("cmu-recovery-outside"), ent, ent);
                    return;
                }
                if (!Dispatch(ent, xform.MapID))
                    _popup.PopupEntity(Loc.GetString("cmu-recovery-busy"), ent, ent);
            },
        });
    }

    private bool Dispatch(Entity<CMURecoveryCallerComponent> caller, MapId planet)
    {
        var pads = new List<EntityUid>();
        var query = EntityQueryEnumerator<DropshipDestinationComponent, TransformComponent>();
        while (query.MoveNext(out var uid, out var pad, out var transform))
        {
            if (transform.MapID == planet && pad.Ship == null && !pad.Home &&
                pad.Destinationtype == DropshipDestinationComponent.DestinationType.Dropship &&
                !HasComp<EphemeralDropshipDestinationComponent>(uid) &&
                !HasComp<ThirdPartyDropshipReturnDestinationComponent>(uid) &&
                (string.IsNullOrEmpty(pad.FactionController) ||
                 string.Equals(pad.FactionController, "thirdparty", StringComparison.OrdinalIgnoreCase)))
                pads.Add(uid);
        }

        if (pads.Count == 0 || !_parties.TryLoadThreatDropship(
                new ResPath("/Maps/CMU14/Dropships/rmc_ert_pmc_shuttle.yml"),
                ThirdPartySystem.DefaultThirdPartyNavConsole, 1, out var load))
            return false;

        using (load.Preparation)
        {
            if (load.LeaderSeats.Count == 0)
                return false;
            var ship = EnsureComp<CMURecoveryShuttleComponent>(load.Grid);
            ship.Caller = caller;
            ship.ReturnPad = load.ReturnPad;
            ship.Console = load.Nav.Owner;
            ship.Seat = load.LeaderSeats[0];
            Comp<ThirdPartyDropshipReturnDestinationComponent>(load.ReturnPad).RetireOnReturn = true;

            // This is an unmanned charter. Keep its controls and doors closed to walk-ins.
            var children = Transform(load.Grid).ChildEnumerator;
            var hatches = 0;
            while (children.MoveNext(out var child))
            {
                if (HasComp<ThreatSpawnMarkerComponent>(child))
                    QueueDel(child);
                if (HasComp<DropshipNavigationComputerComponent>(child))
                {
                    var whitelist = EnsureComp<WhitelistedShuttleComponent>(child);
                    whitelist.AutoReturn = false;
                    Dirty(child, whitelist);
                    RemComp<ActivatableUIComponent>(child);
                }
                if (HasComp<DoorComponent>(child))
                {
                    EnsureComp<CMURecoveryHatchComponent>(child);
                    hatches++;
                }
            }

            if (hatches == 0)
                return false;
            _random.Shuffle(pads);
            var permissions = Comp<WhitelistedShuttleComponent>(ship.Console);
            foreach (var zone in pads)
            {
                // As with threat ships, a neutral approach and the deep-space return
                // have different landing permissions.
                permissions.Faction = Comp<DropshipDestinationComponent>(zone).FactionController;
                Dirty(ship.Console, permissions);
                if (!_dropship.FlyTo(load.Nav, zone, null, startupTime: 4, hyperspaceTime: 15) ||
                    !HasComp<FTLComponent>(load.Grid))
                    continue;
                permissions.Faction = "thirdparty";
                Dirty(ship.Console, permissions);
                ship.LandingZone = zone;
                _parties.AcceptThreatDropship(load);
                _dispatched.Add(caller.Comp.Faction);
                Notify(ship, "cmu-recovery-dispatched");
                return true;
            }
            return false;
        }
    }

    private void Notify(CMURecoveryShuttleComponent ship, string key)
    {
        if (!Exists(ship.Caller) || !Exists(ship.LandingZone))
            return;
        var text = Loc.GetString(key, ("zone", Name(ship.LandingZone)));
        _popup.PopupEntity(text, ship.Caller, ship.Caller, PopupType.Large);
        if (TryComp<ActorComponent>(ship.Caller, out var actor))
            _chat.DispatchServerMessage(actor.PlayerSession, text);
    }

    private void OnArrival(Entity<CMURecoveryShuttleComponent> ent, ref FTLCompletedEvent args)
    {
        var ship = ent.Comp;
        if (ship.Phase == RecoveryPhase.Inbound && CompOrNull<TransformComponent>(ship.LandingZone)?.MapUid == args.MapUid)
        {
            ship.Phase = RecoveryPhase.Boarding;
            ship.Departure = _timing.CurTime + TimeSpan.FromMinutes(7);
            Notify(ship, "cmu-recovery-arrived");
        }
        else if (ship.Phase == RecoveryPhase.Returning && CompOrNull<TransformComponent>(ship.ReturnPad)?.MapUid == args.MapUid)
        {
            ship.Phase = RecoveryPhase.Complete;
            if (ship.Boarded)
                Notify(ship, "cmu-recovery-safe");
        }
    }

    private void OnBoardVerbs(Entity<CMURecoveryHatchComponent> ent, ref GetVerbsEvent<Verb> args)
    {
        var user = args.User;
        if (!args.CanAccess || !args.CanInteract || Transform(ent).GridUid is not { } grid ||
            !TryComp<CMURecoveryShuttleComponent>(grid, out var ship) || !CanBoard(ship, user))
            return;
        args.Verbs.Add(new Verb
        {
            Text = Loc.GetString("cmu-recovery-board"),
            ConfirmationPopup = true,
            Act = () =>
            {
                if (!CanBoard(ship, user) || Transform(ent).GridUid != grid ||
                    !_interaction.InRangeUnobstructed(user, ent.Owner))
                    return;
                if (HasPassenger(user))
                {
                    _popup.PopupEntity(Loc.GetString("cmu-recovery-alone"), ent, user);
                    return;
                }

                _transform.SetCoordinates(user, Transform(ship.Seat).Coordinates);
                ship.Boarded = true;
                _popup.PopupEntity(Loc.GetString("cmu-recovery-departing"), user, user);
            },
        });
    }

    private bool CanBoard(CMURecoveryShuttleComponent ship, EntityUid user) =>
        ship.Phase == RecoveryPhase.Boarding && !ship.Boarded && ship.Caller == user &&
        _timing.CurTime < ship.Departure && Exists(ship.Seat) && Free(user);

    private bool HasPassenger(EntityUid parent)
    {
        var children = Transform(parent).ChildEnumerator;
        while (children.MoveNext(out var child))
        {
            if (HasComp<MobStateComponent>(child) || HasPassenger(child))
                return true;
        }
        return false;
    }

    private void OnTakeoff(Entity<CMURecoveryShuttleComponent> ent, ref FTLStartedEvent args)
    {
        // Wait until the ship has moved, or grid traversal can put people right back on it.
        if (ent.Comp.Phase != RecoveryPhase.Returning || args.FromMapUid is not { } colony)
            return;

        var occupants = EntityQueryEnumerator<MobStateComponent, TransformComponent>();
        while (occupants.MoveNext(out var uid, out _, out var xform))
        {
            if (xform.GridUid != ent.Owner || uid == ent.Comp.Caller && ent.Comp.Boarded)
                continue;
            if (CompOrNull<BuckleComponent>(uid)?.BuckledTo != null)
                _buckle.Unbuckle(uid, null);
            var position = _transform.WithEntityId(xform.Coordinates, ent.Owner).Position;
            _transform.SetCoordinates(uid, new EntityCoordinates(colony, Vector2.Transform(position, args.FTLFrom)));
        }
    }

    public override void Update(float frameTime)
    {
        var query = EntityQueryEnumerator<CMURecoveryShuttleComponent>();
        while (query.MoveNext(out var uid, out var ship))
        {
            if (ship.Phase != RecoveryPhase.Boarding || (!ship.Boarded && _timing.CurTime < ship.Departure) ||
                _timing.CurTime < ship.RetryAt || HasComp<FTLComponent>(uid))
                continue;
            ship.RetryAt = _timing.CurTime + TimeSpan.FromSeconds(5);
            if (TryComp<DropshipNavigationComputerComponent>(ship.Console, out var nav) && Exists(ship.ReturnPad) &&
                _dropship.FlyTo((ship.Console, nav), ship.ReturnPad, null, startupTime: 4, hyperspaceTime: 15))
                ship.Phase = RecoveryPhase.Returning;
        }
    }
}
