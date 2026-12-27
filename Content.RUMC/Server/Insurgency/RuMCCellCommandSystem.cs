using System.Linq;
using Content.Server._RMC14.TacticalMap;
using Content.Server.CMU14.Insurgency;
using Content.Server.Players.PlayTimeTracking;
using Content.Shared._RMC14.Chat;
using Content.Shared._RMC14.Cryostorage;
using Content.Shared._RMC14.Marines.Announce;
using Content.Shared._RMC14.Marines.Squads;
using Content.Shared._RMC14.Tracker.SquadLeader;
using Content.Shared._RuMC14.Insurgency;
using Content.Shared.CMU14.Threats.Mobs.CLF;
using Content.Shared.GameTicking;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Mind;
using Content.Shared.Mobs;
using Content.Shared.Mobs.Systems;
using Content.Shared.Roles;
using Content.Shared.Roles.Jobs;
using Robust.Shared.Player;
using Robust.Shared.Prototypes;
using Robust.Shared.Utility;

namespace Content.Server._RuMC14.Insurgency;

public sealed partial class RuMCCellCommandSystem : EntitySystem
{
    [Dependency] private InsurgencyFactionApplySystem _apply = default!;
    [Dependency] private InsurgentBoardSystem _board = default!;
    [Dependency] private IPrototypeManager _prototypes = default!;
    [Dependency] private PlayTimeTrackingManager _time = default!;
    [Dependency] private SharedJobSystem _jobs = default!;
    [Dependency] private SharedMindSystem _minds = default!;
    [Dependency] private SharedHandsSystem _hands = default!;
    [Dependency] private MobStateSystem _mobs = default!;
    [Dependency] private SharedCMChatSystem _chat = default!;
    [Dependency] private SquadSystem _squads = default!;
    [Dependency] private SquadLeaderTrackerSystem _tracker = default!;
    [Dependency] private SharedUserInterfaceSystem _ui = default!;

    private const string LeaderJob = "AU14JobCLFCellLeader";
    private const string AnnouncementGroup = "RuMCCell";
    internal static readonly EntProtoId CellSquad = "SquadCLF";
    internal static readonly EntProtoId Tablet = "RuMCTabletCLF";
    private static readonly EntProtoId Kit = "AU14HeavyCellKit";
    private EntityUid? _tablet;
    private readonly HashSet<EntityUid> _removed = new();
    private string? _issuedTo;
    private bool _reevaluate;

    public override void Initialize()
    {
        SubscribeLocalEvent<RoundRestartCleanupEvent>(_ =>
        {
            _issuedTo = null;
            _tablet = null;
            _removed.Clear();
            _board.Commander = null;
            _reevaluate = false;
        });
        SubscribeLocalEvent<InsurgencyFactionAppliedEvent>((ref InsurgencyFactionAppliedEvent _) => SelectCommander());
        SubscribeLocalEvent<PlayerSpawnCompleteEvent>(OnSpawn);
        SubscribeLocalEvent<CLFMemberComponent, PlayerAttachedEvent>(OnRosterChanged);
        SubscribeLocalEvent<CLFMemberComponent, PlayerDetachedEvent>(OnRosterChanged);
        SubscribeLocalEvent<CLFMemberComponent, ComponentAdd>(OnRosterChanged);
        SubscribeLocalEvent<CLFMemberComponent, ComponentRemove>(OnMemberRemoved);
        SubscribeLocalEvent<SquadLeaderTrackerComponent, ComponentShutdown>(OnTrackerShutdown);
        SubscribeLocalEvent<CLFMemberComponent, EnteredCryostorageEvent>(OnRosterChanged);
        SubscribeLocalEvent<CLFMemberComponent, LeftCryostorageEvent>(OnRosterChanged);
        SubscribeLocalEvent<CLFMemberComponent, MobStateChangedEvent>(OnMobStateChanged);
    }

    private void OnMobStateChanged(Entity<CLFMemberComponent> ent, ref MobStateChangedEvent args)
    {
        if (args.NewMobState == MobState.Dead || args.OldMobState == MobState.Dead)
            _reevaluate = true;
    }

    private void OnRosterChanged<T>(Entity<CLFMemberComponent> ent, ref T args)
        => _reevaluate = true;

    private void OnTrackerShutdown(Entity<SquadLeaderTrackerComponent> ent, ref ComponentShutdown args)
    {
        // A visor or headset can remove its tracker on unequip.
        if (HasComp<CLFMemberComponent>(ent))
            _reevaluate = true;
    }

    private void OnMemberRemoved(Entity<CLFMemberComponent> ent, ref ComponentRemove args)
    {
        if (!TerminatingOrDeleted(ent))
            _removed.Add(ent);
        _reevaluate = true;
    }

    public override void Update(float frameTime)
    {
        // Wait for detach, component removal and cryostorage transitions to finish.
        if (_reevaluate)
            SelectCommander();
    }

    private void OnSpawn(PlayerSpawnCompleteEvent ev)
    {
        if (ev.JobId == LeaderJob)
        {
            if (!_board.Active)
            {
                _hands.PickupOrDrop(ev.Mob, SpawnAtPosition(Kit, Transform(ev.Mob).Coordinates));
                return;
            }

            LeaderArrived(ev.Mob);
        }
        else if (HasComp<CLFMemberComponent>(ev.Mob))
            _reevaluate = true;
    }

    internal void LeaderArrived(EntityUid leader)
    {
        if (!_squads.TryEnsureSquad(CellSquad, out var squad))
            return;
        JoinCell(leader, squad);
        SetCommander(leader, true);
    }

    private void JoinCell(EntityUid member, Entity<SquadTeamComponent> squad)
    {
        EnsureComp<CMUAnnouncementGroupMemberComponent>(member).Groups.Add(AnnouncementGroup);
        if (!_squads.TryGetMemberSquad(member, out var current) || current.Owner != squad.Owner)
        {
            _tracker.RuMCInitCellTracker(member);
            _squads.AssignSquad(member, squad.AsNullable(), null);
        }
        else if (_tracker.CMUTryGrantSquadVisorTracker(member))
            _tracker.RuMCRefreshCell(squad);

        // The map snapshots both faction and squad data, so update it after the roster.
        EntityManager.System<TacticalMapSystem>().SyncCellMap(member);
    }

    private void LeaveCell(EntityUid member)
    {
        if (TerminatingOrDeleted(member) || HasComp<CLFMemberComponent>(member))
            return;

        if (TryComp(member, out CMUAnnouncementGroupMemberComponent? group))
            group.Groups.Remove(AnnouncementGroup);

        if (_squads.TryGetMemberSquad(member, out var current) && Prototype(current)?.ID == CellSquad.Id)
        {
            _ui.CloseUi(member, SquadLeaderTrackerUI.Key);
            RemComp<FireteamLeaderComponent>(member);
            _squads.RemoveSquad(member, null);
            _tracker.RuMCRemoveCellTracker(member);
        }

        EntityManager.System<TacticalMapSystem>().SyncCellMap(member);
    }

    private void SelectCommander()
    {
        _reevaluate = false;
        foreach (var removed in _removed)
            LeaveCell(removed);
        _removed.Clear();
        if (!_board.Active || !_squads.TryEnsureSquad(CellSquad, out var squad))
            return;

        // Wait for the ballot before choosing a deputy, unless the original leader already got the kit.
        var elect = _issuedTo != null || _apply.GetActiveFaction() != null;
        var trackers = elect ? _prototypes.EnumeratePrototypes<JobPrototype>()
            .Where(IsCellJob).Select(job => job.PlayTimeTracker.Id).Distinct().ToArray() : [];
        var candidates = new List<(EntityUid Member, bool Leader, TimeSpan Time)>();
        // This query excludes paused entities, including players in cryostorage.
        var members = EntityQueryEnumerator<CLFMemberComponent, ActorComponent>();
        while (members.MoveNext(out var member, out _, out var actor))
        {
            if (TerminatingOrDeleted(member) || _mobs.IsDead(member))
                continue;

            JoinCell(member, squad);
            if (!elect || !_minds.TryGetMind(member, out var mind, out _)
                || !_jobs.MindTryGetJob(mind, out var job) || !IsCellJob(job))
                continue;

            var time = _time.TryGetTrackerTimes(actor.PlayerSession, out var times)
                ? CellTime(trackers, times)
                : TimeSpan.Zero;
            candidates.Add((member, job.ID == LeaderJob, time));
        }

        if (!elect)
            return;

        // Ordinary late joins must not displace a serving deputy.
        var next = SelectRecipient(candidates, _board.Commander);
        SetCommander(next?.Member, next?.Leader ?? false);
    }

    private static bool IsCellJob(JobPrototype job)
        => job.RoundForce == "CLF" && job.ID.StartsWith("AU14JobCLF", StringComparison.Ordinal);

    internal static TimeSpan CellTime(IEnumerable<string> trackers, IReadOnlyDictionary<string, TimeSpan> times)
        => TimeSpan.FromTicks(trackers.Sum(id => times.GetValueOrDefault(id).Ticks));

    internal static (EntityUid Member, bool Leader)? SelectRecipient(
        List<(EntityUid Member, bool Leader, TimeSpan Time)> candidates, EntityUid? incumbent = null)
    {
        if (candidates.Count == 0)
            return null;

        var best = candidates.OrderByDescending(c => c.Leader).ThenByDescending(c => c.Member == incumbent)
            .ThenByDescending(c => c.Time).ThenBy(c => c.Member.Id).First();
        return (best.Member, best.Leader);
    }

    private void SetCommander(EntityUid? next, bool leader)
    {
        var previous = _board.Commander;
        if (previous == next)
            return;

        _board.Commander = next;
        if (previous is { } old && !TerminatingOrDeleted(old))
        {
            RemComp<RuMCCellCommanderComponent>(old);
            RemComp<SquadLeaderComponent>(old);
            if (_tablet is { } tablet && !TerminatingOrDeleted(tablet))
                _ui.CloseUis(tablet, old);
            if (leader && HasComp<CLFMemberComponent>(old) && HasComp<ActorComponent>(old) && !_mobs.IsDead(old))
                _chat.ChatMessageToOne(Loc.GetString("rumc-field-handover"), old);
        }

        if (next is not { } member)
        {
            if (_squads.TryGetSquad(CellSquad, out var remaining))
                _tracker.RuMCRefreshCell(remaining);
            return;
        }

        if (!_squads.TryGetMemberSquad(member, out var squad))
            return;
        _tracker.CMUMoveToFireteam(squad, member, null, member);
        EnsureComp<SquadLeaderComponent>(member);
        EnsureComp<RuMCCellCommanderComponent>(member);
        _tracker.RuMCRefreshCell(squad);
        if (_issuedTo == null)
        {
            _issuedTo = Name(member);
            _hands.PickupOrDrop(member, SpawnAtPosition(Kit, Transform(member).Coordinates));
            _tablet = SpawnAtPosition(Tablet, Transform(member).Coordinates);
            _hands.PickupOrDrop(member, _tablet.Value);
            if (!leader)
                _chat.ChatMessageToOne(Loc.GetString("rumc-field-kit"), member);
            return;
        }

        if (!leader)
            _chat.ChatMessageToOne(Loc.GetString("rumc-field-deputy"), member);
        _chat.ChatMessageToOne(Loc.GetString("rumc-field-kit-holder", ("name", FormattedMessage.EscapeText(_issuedTo))), member);
    }
}
