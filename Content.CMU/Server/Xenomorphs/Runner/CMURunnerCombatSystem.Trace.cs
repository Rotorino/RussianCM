using System.Linq;
using Content.Server.Administration;
using Content.Server.NPC.Components;
using Content.Shared.Administration;
using Robust.Shared.Console;

namespace Content.Server.CMU14.Xenomorphs.Runner;

public sealed partial class CMURunnerCombatComponent
{
    public TimeSpan NextTrace, TraceHeartbeat;
    public bool TraceAlive;
    public RunnerDecision TraceDecision;
    public EntityUid? TraceTarget;
    public string? TraceReason;
    public Vector2i? TraceGoal;
    public string? TraceAbility;
    public float TraceIncoming, TraceOutgoing;
}

public sealed partial class CMURunnerCombatSystem
{
    // Store values, never references to entities/components. Delay formatting
    // until an admin requests history or enables the server log stream.
    private readonly Queue<DecisionSample> _history = new();
    private bool _stream;
    private NetEntity? _filter;

    private readonly record struct DecisionSample(double Time, NetEntity Id, string Caste, int Map,
        Vector2i At, Vector2i? Goal, SteeringStatus? Steering, NetEntity? Target, Vector2i? Seen,
        RunnerDecision Action, string Reason, float Wounds, bool Alive, Vector2i? Shelter, bool Blocked,
        int Options, float Risk, float Cost, bool Withdrawing, bool Resting, string? Ability,
        float Incoming, float Outgoing, int Attackers, float ExpectedDamage, float Exposure, bool Commit)
    {
        public override string ToString() => FormattableString.Invariant(
            $"[xenotrace] t={Time:F2} id={Id} {Caste} map={Map} at={At} goal={Goal} steer={Steering} target={Target} seen={Seen} alive={Alive} wounds={Wounds:P0} action={Action} ability={Ability} damageIn={Incoming:F1} damageOut={Outgoing:F1} retreat={Withdrawing} rest={Resting} shelter={Shelter} blocked={Blocked} options={Options} risk={Risk:F1} cost={Cost:F1} attackers={Attackers} expected={ExpectedDamage:F1} exposure={Exposure:F2} commit={Commit} reason={Reason}");
    }

    private void TraceDecision(EntityUid uid, CMURunnerCombatComponent brain, TimeSpan now, bool alive)
    {
        brain.NextTrace = now + TimeSpan.FromSeconds(.25);
        var here = _xform.GetMoverCoordinates(uid);
        TryComp<NPCSteeringComponent>(uid, out var steering);
        Vector2i? goal = steering != null && steering.Coordinates.EntityId == here.EntityId
            ? steering.Coordinates.Position.Floored() : null;
        if (brain.TraceAlive == alive && now < brain.TraceHeartbeat && brain.TraceDecision == brain.Decision &&
            brain.TraceIncoming == 0 && brain.TraceOutgoing == 0 && brain.TraceAbility == null &&
            brain.TraceReason == brain.PlanReason && brain.TraceTarget == brain.Target && brain.TraceGoal == goal) return;
        brain.TraceHeartbeat = now + TimeSpan.FromSeconds(2);
        brain.TraceAlive = alive;
        brain.TraceDecision = brain.Decision;
        brain.TraceTarget = brain.Target;
        brain.TraceReason = brain.PlanReason;
        brain.TraceGoal = goal;
        TryComp<CMUCasteCoordinationComponent>(uid, out var member);
        var route = member?.ReturnRoute;
        var sample = new DecisionSample(now.TotalSeconds, GetNetEntity(uid), MetaData(uid).EntityPrototype?.ID ?? "?",
            (int) Transform(uid).MapID, here.Position.Floored(), goal, steering?.Status,
            (member?.VehicleTarget ?? brain.Target) is {} target && !TerminatingOrDeleted(target) ? GetNetEntity(target) : null,
            (member?.RecoveryThreat is {} threat && now - threat.Time < TimeSpan.FromSeconds(6) &&
                threat.At.MapId == Transform(uid).MapID ? _xform.ToCoordinates(here.EntityId, threat.At) : brain.LastSeen)?.Position.Floored(),
            brain.Decision, brain.PlanReason, WoundFraction(uid), alive, route?.Shelter?.Position.Floored(),
            route?.Blocked == true, route?.RecoveryCandidates ?? 0, route?.RecoveryRisk ?? 0, route?.RouteCost ?? 0,
            member?.Withdrawing == true, brain.RestingInCover, brain.TraceAbility, brain.TraceIncoming, brain.TraceOutgoing,
            member?.BreachCount ?? 0, member?.BreachDamage ?? 0, member?.BreachCost ?? 0, member?.BreachTarget != null);
        brain.TraceAbility = null;
        brain.TraceIncoming = brain.TraceOutgoing = 0;
        if (_history.Count >= 4096) _history.Dequeue();
        _history.Enqueue(sample);
        if (_stream && (_filter == null || _filter == sample.Id)) Log.Info(sample.ToString());
    }

    private void ClearTraces()
    {
        _history.Clear();
        SetTraceStream(false, null);
    }

    public void SetTraceStream(bool enabled, NetEntity? id)
    {
        _stream = enabled;
        _filter = id;
    }

    public IEnumerable<string> RecentDecisions(NetEntity? id) =>
        _history.Where(s => id == null || id == s.Id).TakeLast(100).Select(s => s.ToString());
}

[AdminCommand(AdminFlags.Admin)]
public sealed class CMUXenoTraceCommand : IConsoleCommand
{
    [Dependency] private readonly IEntityManager _entities = default!;
    public string Command => "xenotrace";
    public string Description => "Inspect xeno AI decisions or stream them to the server log.";
    public string Help => "xenotrace dump [netId] | xenotrace on [netId] | xenotrace off";

    public void Execute(IConsoleShell shell, string argStr, string[] args)
    {
        NetEntity id = default;
        if (args.Length is < 1 or > 2 || args[0] is not ("dump" or "on" or "off") ||
            args.Length == 2 && (args[0] == "off" || !NetEntity.TryParse(args[1], out id)))
        {
            shell.WriteError(Help);
            return;
        }
        var ai = _entities.System<CMURunnerCombatSystem>();
        NetEntity? filter = args.Length == 2 ? id : null;
        if (args[0] == "dump")
        {
            foreach (var line in ai.RecentDecisions(filter).DefaultIfEmpty("No matching decisions this round."))
                shell.WriteLine(line);
            return;
        }
        ai.SetTraceStream(args[0] == "on", filter);
        shell.WriteLine(args[0] == "off" ? "Xeno AI log stream disabled." :
            $"Streaming [xenotrace] for {filter?.ToString() ?? "all AI xenos"} until disabled or round restart.");
    }
}
