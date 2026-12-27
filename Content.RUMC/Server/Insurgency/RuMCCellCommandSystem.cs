using System.Linq;
using Content.Server._RuMC14.Squads;
using Content.Server.CMU14.Insurgency;
using Content.Server.Players.PlayTimeTracking;
using Content.Shared._RMC14.Chat;
using Content.Shared._RMC14.Cryostorage;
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

    private const string LeaderJob = "AU14JobCLFCellLeader";
    private static readonly EntProtoId Kit = "AU14HeavyCellKit";
    private string? _issuedTo;
    private bool _reevaluate;

    public override void Initialize()
    {
        SubscribeLocalEvent<RoundRestartCleanupEvent>(_ =>
        {
            _issuedTo = null;
            _board.Commander = null;
            _reevaluate = false;
        });
        SubscribeLocalEvent<InsurgencyFactionAppliedEvent>((ref InsurgencyFactionAppliedEvent _) => SelectCommander());
        SubscribeLocalEvent<PlayerSpawnCompleteEvent>(OnSpawn);
        SubscribeLocalEvent<CLFMemberComponent, PlayerAttachedEvent>(OnRosterChanged);
        SubscribeLocalEvent<CLFMemberComponent, PlayerDetachedEvent>(OnRosterChanged);
        SubscribeLocalEvent<CLFMemberComponent, ComponentStartup>(OnRosterChanged);
        SubscribeLocalEvent<CLFMemberComponent, ComponentShutdown>(OnRosterChanged);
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

    internal void LeaderArrived(EntityUid leader) => SetCommander(leader, true);

    private void SelectCommander()
    {
        _reevaluate = false;
        // Wait for the ballot before choosing a deputy, unless the original leader already got the kit.
        if (!_board.Active || (_issuedTo == null && _apply.GetActiveFaction() == null))
            return;

        var trackers = _prototypes.EnumeratePrototypes<JobPrototype>()
            .Where(IsCellJob).Select(job => job.PlayTimeTracker.Id).Distinct().ToArray();
        var candidates = new List<(EntityUid Member, bool Leader, TimeSpan Time)>();
        // This query excludes paused entities, including players in cryostorage.
        var members = EntityQueryEnumerator<CLFMemberComponent, ActorComponent>();
        while (members.MoveNext(out var member, out _, out var actor))
        {
            if (TerminatingOrDeleted(member) || _mobs.IsDead(member)
                || !_minds.TryGetMind(member, out var mind, out _)
                || !_jobs.MindTryGetJob(mind, out var job) || !IsCellJob(job))
                continue;

            var time = _time.TryGetTrackerTimes(actor.PlayerSession, out var times)
                ? CellTime(trackers, times)
                : TimeSpan.Zero;
            candidates.Add((member, job.ID == LeaderJob, time));
        }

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
            RemComp<RuMCFieldCommandComponent>(old);
            if (leader && HasComp<CLFMemberComponent>(old) && HasComp<ActorComponent>(old) && !_mobs.IsDead(old))
                _chat.ChatMessageToOne(Loc.GetString("rumc-field-handover"), old);
        }

        if (next is not { } member)
            return;

        EnsureComp<RuMCFieldCommandComponent>(member);
        if (_issuedTo == null)
        {
            _issuedTo = Name(member);
            _hands.PickupOrDrop(member, SpawnAtPosition(Kit, Transform(member).Coordinates));
            if (!leader)
                _chat.ChatMessageToOne(Loc.GetString("rumc-field-kit"), member);
            return;
        }

        if (!leader)
            _chat.ChatMessageToOne(Loc.GetString("rumc-field-deputy"), member);
        _chat.ChatMessageToOne(Loc.GetString("rumc-field-kit-holder", ("name", FormattedMessage.EscapeText(_issuedTo))), member);
    }
}
