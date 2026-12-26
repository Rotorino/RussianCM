using System.Linq;
using Content.Server.CMU14.Squads;
using Content.Server.Players.PlayTimeTracking;
using Content.Shared._RMC14.Chat;
using Content.Shared.CMU14.Threats.Mobs.CLF;
using Content.Shared.GameTicking;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Mind;
using Content.Shared.Mobs.Systems;
using Content.Shared.Roles;
using Content.Shared.Roles.Jobs;
using Robust.Shared.Player;
using Robust.Shared.Prototypes;

namespace Content.Server.CMU14.Insurgency.CellKit;

public sealed partial class InsurgencyCellKitSystem
{
    [Dependency] private PlayTimeTrackingManager _time = default!;
    [Dependency] private SharedJobSystem _jobs = default!;
    [Dependency] private SharedMindSystem _minds = default!;
    [Dependency] private SharedHandsSystem _hands = default!;
    [Dependency] private MobStateSystem _mobs = default!;
    [Dependency] private SharedCMChatSystem _chat = default!;

    private const string LeaderJob = "AU14JobCLFCellLeader";
    private static readonly EntProtoId Kit = "AU14HeavyCellKit";
    private bool _issued;

    private void InitializeIssue()
    {
        SubscribeLocalEvent<RoundRestartCleanupEvent>(_ =>
        {
            _issued = false;
            _insurgentBoard.ActingLeader = null;
        });
        SubscribeLocalEvent<InsurgencyFactionAppliedEvent>((ref InsurgencyFactionAppliedEvent _) => TryIssue());
        SubscribeLocalEvent<PlayerSpawnCompleteEvent>(OnSpawn);
        SubscribeLocalEvent<CLFMemberComponent, PlayerAttachedEvent>(OnAttached);
    }

    private void OnAttached(Entity<CLFMemberComponent> ent, ref PlayerAttachedEvent args)
    {
        if (!_issued && _apply.GetActiveFaction() != null)
            TryIssue();
    }

    private void OnSpawn(PlayerSpawnCompleteEvent ev)
    {
        if (ev.JobId == LeaderJob)
        {
            if (!_insurgentBoard.Active)
            {
                _hands.PickupOrDrop(ev.Mob, SpawnAtPosition(Kit, Transform(ev.Mob).Coordinates));
                return;
            }

            LeaderArrived(ev.Mob);
        }
        else if (!_issued && HasComp<CLFMemberComponent>(ev.Mob) && _apply.GetActiveFaction() != null)
            TryIssue();
    }

    internal void LeaderArrived(EntityUid leader)
    {
        if (_insurgentBoard.ActingLeader is { } deputy)
        {
            _insurgentBoard.ActingLeader = null;
            if (!TerminatingOrDeleted(deputy))
            {
                RemComp<CMUFieldCommandComponent>(deputy);
                _chat.ChatMessageToOne(Loc.GetString("cmu-field-handover"), deputy);
                _chat.ChatMessageToOne(Loc.GetString("cmu-field-kit-holder", ("name", Name(deputy))), leader);
            }
        }

        if (_issued)
            EnsureComp<CMUFieldCommandComponent>(leader);
        else
            Grant(leader, false);
    }

    // Wait for the ballot to close so round-start spawn order never decides who gets the kit.
    private void TryIssue()
    {
        if (_issued || !_insurgentBoard.Active)
            return;

        var trackers = _protoMan.EnumeratePrototypes<JobPrototype>()
            .Where(IsCellJob).Select(job => job.PlayTimeTracker.Id).Distinct().ToArray();
        var candidates = new List<(EntityUid Member, bool Leader, TimeSpan Time)>();
        var members = EntityQueryEnumerator<CLFMemberComponent, ActorComponent>();
        while (members.MoveNext(out var member, out _, out var actor))
        {
            if (_mobs.IsDead(member) || !_minds.TryGetMind(member, out var mind, out _)
                || !_jobs.MindTryGetJob(mind, out var job) || !IsCellJob(job))
                continue;

            var time = _time.TryGetTrackerTimes(actor.PlayerSession, out var times)
                ? CellTime(trackers, times)
                : TimeSpan.Zero;
            candidates.Add((member, job.ID == LeaderJob, time));
        }

        if (SelectRecipient(candidates) is { } recipient)
            Grant(recipient.Member, !recipient.Leader);
    }

    private static bool IsCellJob(JobPrototype job)
        => job.RoundForce == "CLF" && job.ID.StartsWith("AU14JobCLF", StringComparison.Ordinal);

    internal static TimeSpan CellTime(IEnumerable<string> trackers, IReadOnlyDictionary<string, TimeSpan> times)
        => TimeSpan.FromTicks(trackers.Sum(id => times.GetValueOrDefault(id).Ticks));

    internal static (EntityUid Member, bool Leader)? SelectRecipient(
        List<(EntityUid Member, bool Leader, TimeSpan Time)> candidates)
    {
        if (candidates.Count == 0)
            return null;

        var best = candidates.OrderByDescending(c => c.Leader).ThenByDescending(c => c.Time)
            .ThenBy(c => c.Member.Id).First();
        return (best.Member, best.Leader);
    }

    private void Grant(EntityUid member, bool acting)
    {
        _issued = true;
        _hands.PickupOrDrop(member, SpawnAtPosition(Kit, Transform(member).Coordinates));
        if (acting)
        {
            _insurgentBoard.ActingLeader = member;
            _chat.ChatMessageToOne(Loc.GetString("cmu-field-kit"), member);
        }

        EnsureComp<CMUFieldCommandComponent>(member);
    }
}
