using System.Linq;
using Content.Server.Administration;
using Content.Server.GameTicking;
using Content.Shared._RMC14.Chat;
using Content.Shared._RMC14.Marines.Squads;
using Content.Shared._RMC14.Tracker.SquadLeader;
using Content.Shared._RuMC14.Insurgency;
using Content.Shared.ActionBlocker;
using Content.Shared.CMU14.Threats.Mobs.CLF;
using Content.Shared.Examine;
using Content.Shared.GameTicking;
using Content.Shared.Interaction;
using Content.Shared.Mind;
using Content.Shared.UserInterface;
using Content.Shared.Verbs;
using Robust.Shared.Map.Components;
using Robust.Shared.Player;
using Robust.Shared.Prototypes;

namespace Content.Server._RuMC14.Insurgency;

public sealed partial class InsurgentBoardSystem : EntitySystem
{
    public static readonly EntProtoId BoardPrototype = "RuCMInsurgentBoard";

    [Dependency] private GameTicker _ticker = default!;
    [Dependency] private SharedMindSystem _minds = default!;
    [Dependency] private SharedInteractionSystem _interaction = default!;
    [Dependency] private SharedMapSystem _maps = default!;
    [Dependency] private ActionBlockerSystem _blocker = default!;
    [Dependency] private ISharedPlayerManager _players = default!;
    [Dependency] private QuickDialogSystem _dialogs = default!;
    [Dependency] private SharedCMChatSystem _chat = default!;

    [Dependency] private SquadSystem _squads = default!;
    private readonly Dictionary<int, string> _orders = new();

    public bool Active => (_ticker.CurrentPreset ?? _ticker.Preset)?.ID == "Insurgency";

    public override void Initialize()
    {
        SubscribeLocalEvent<InsurgentBoardComponent, ExaminedEvent>(OnExamined);
        SubscribeLocalEvent<InsurgentBoardComponent, ActivatableUIOpenAttemptEvent>(OnOpenAttempt);
        SubscribeLocalEvent<InsurgentBoardComponent, GetVerbsEvent<Verb>>(OnVerbs);
        SubscribeLocalEvent<RoundRestartCleanupEvent>(_ => _orders.Clear());
    }

    public bool CanDeploy(EntityUid user)
    {
        var transform = Transform(user);
        if (!IsLeader(user) || transform.GridUid is not {} grid || !TryComp(grid, out MapGridComponent? mapGrid) ||
            _maps.GetTileRef(grid, mapGrid, transform.Coordinates).Tile.IsEmpty)
            return false;

        var boards = EntityQueryEnumerator<InsurgentBoardComponent>();
        while (boards.MoveNext(out var uid, out _))
        {
            if (!TerminatingOrDeleted(uid) && !EntityManager.IsQueuedForDeletion(uid))
                return false;
        }

        return true;
    }

    public bool CanRead(EntityUid board, EntityUid user)
    {
        return Active && HasComp<CLFMemberComponent>(user) && HasComp<InsurgentBoardComponent>(board) &&
            Transform(board).Anchored && _blocker.CanInteract(user, board) &&
            _interaction.InRangeUnobstructed(user, board);
    }

    public bool CanWrite(EntityUid board, EntityUid user)
    {
        return CanRead(board, user) && IsLeader(user);
    }

    // RuMC: the board and the command tablet share one commander.
    internal EntityUid? Commander;

    internal bool IsCellMap(EntityUid source) =>
        HasComp<InsurgentBoardComponent>(source) || Prototype(source)?.ID == RuMCCellCommandSystem.Tablet.Id;

    internal bool CanReadMap(EntityUid source, EntityUid user)
    {
        if (Prototype(source)?.ID != RuMCCellCommandSystem.Tablet.Id)
            return CanRead(source, user);

        return IsLeader(user) && HasComp<RuMCCellCommanderComponent>(user) &&
            _blocker.CanInteract(user, source) && _interaction.InRangeUnobstructed(user, source);
    }

    internal bool CanWriteMap(EntityUid source, EntityUid user) =>
        IsLeader(user) && CanReadMap(source, user);

    internal bool IsLeader(EntityUid user)
    {
        return Active && Commander == user && HasComp<CLFMemberComponent>(user)
            && HasComp<ActorComponent>(user) && _minds.TryGetMind(user, out _, out _);
    }
    // RuMC end

    private void OnOpenAttempt(Entity<InsurgentBoardComponent> board, ref ActivatableUIOpenAttemptEvent args)
    {
        if (!CanRead(board.Owner, args.User))
            args.Cancel();
    }

    private void OnExamined(Entity<InsurgentBoardComponent> board, ref ExaminedEvent args)
    {
        if (!CanRead(board, args.Examiner))
            return;

        foreach (var line in DescribeSquads())
            args.PushText(line);
    }

    // The compass owns the roster. The board only stores orders by fireteam slot.
    private IEnumerable<(int Index, string Name, SquadLeaderTrackerFireteam Team)> Fireteams()
    {
        if (!_squads.TryGetSquad(RuMCCellCommandSystem.CellSquad, out var squad))
            yield break;

        var teams = squad.Comp.Fireteams.Fireteams;
        for (var i = 0; i < teams.Length; i++)
        {
            if (teams[i] is not { Members.Count: > 0 } team)
                continue;
            var name = Loc.GetString("cmu-overwatch-roster-group-fireteam", ("number", i + 1));
            if (!string.IsNullOrWhiteSpace(team.Nickname))
                name += $" · {team.Nickname}";
            yield return (i, name, team);
        }
    }

    public IEnumerable<string> DescribeSquads()
    {
        foreach (var (index, name, team) in Fireteams())
        {
            var members = string.Join(", ", team.Members!.Values.Select(m => m.Name).Order());
            yield return Loc.GetString("rumc-insfor-roster", ("squad", name), ("leader", team.Leader?.Name ?? "-"),
                ("members", members), ("orders", _orders.GetValueOrDefault(index, "")));
        }
    }

    private void OnVerbs(Entity<InsurgentBoardComponent> board, ref GetVerbsEvent<Verb> args)
    {
        var user = args.User;
        if (!args.CanAccess || !args.CanInteract || !CanWrite(board, user) ||
            !_players.TryGetSessionByEntity(user, out var session))
            return;

        foreach (var (index, name, _) in Fireteams())
        {
            var label = Loc.GetString("rumc-cell-order", ("team", name));
            args.Verbs.Add(new Verb
            {
                Text = label,
                Act = () => _dialogs.OpenDialog<string>(session, label, Loc.GetString("rumc-insfor-orders-input"), input =>
                {
                    if (session.AttachedEntity != user || TerminatingOrDeleted(board) || !CanWrite(board, user))
                        return;

                    var saved = IssueOrders(index, input.Trim());
                    _chat.ChatMessageToOne(Loc.GetString(saved ? "rumc-insfor-saved" : "rumc-cell-invalid-order"), user);
                }),
            });
        }
    }

    private bool IssueOrders(int index, string orders)
    {
        if (orders.Length is 0 or > 240 || orders.Any(char.IsControl))
            return false;

        foreach (var (slot, name, team) in Fireteams())
        {
            if (slot != index)
                continue;

            _orders[index] = orders;
            foreach (var id in team.Members!.Keys)
            {
                if (TryGetEntity(id, out var member) && HasComp<CLFMemberComponent>(member))
                    _chat.ChatMessageToOne(Loc.GetString("rumc-insfor-orders-received", ("squad", name), ("orders", orders)), member.Value);
            }
            return true;
        }

        return false;
    }
}
