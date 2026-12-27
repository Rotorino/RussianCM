using System.Linq;
using Content.Server._RuMC14.Insurgency;
using Content.Server.Actions;
using Content.Server.EUI;
using Content.Shared._RMC14.Chat;
using Content.Shared._RMC14.Marines.Squads;
using Content.Shared._RMC14.Tracker.SquadLeader;
using Content.Shared._RuMC14.Squads;
using Content.Shared.ActionBlocker;
using Content.Shared.Administration.Logs;
using Content.Shared.Chat;
using Content.Shared.CMU14.Round.Roles;
using Content.Shared.CMU14.Squads;
using Content.Shared.CMU14.Threats.Mobs.CLF;
using Content.Shared.CMU14.Weapons.Ranged.IFF;
using Content.Shared.Database;
using Content.Shared.Eui;
using Content.Shared.GameTicking;
using Content.Shared.Mind;
using Content.Shared.Mobs.Systems;
using Content.Shared.Roles;
using Content.Shared.Roles.Jobs;
using Robust.Shared.Player;
using Robust.Shared.Prototypes;
using Robust.Shared.Timing;
using Robust.Shared.Utility;

namespace Content.Server._RuMC14.Squads;

[RegisterComponent]
public sealed partial class RuMCFieldCommandComponent : Component
{
    public EntityUid? Action;
    public TimeSpan NextAnnouncement;
    public RuMCFieldCommandEui? Panel;
}

public sealed partial class RuMCFieldCommandSystem : EntitySystem
{
    private static readonly EntProtoId CommandAction = "CMUActionFieldCommand";
    [Dependency] private ActionsSystem _actions = default!;
    [Dependency] private ActionBlockerSystem _blocker = default!;
    [Dependency] private EuiManager _eui = default!;
    [Dependency] private InsurgentBoardSystem _board = default!;
    [Dependency] private SquadLeaderTrackerSystem _tracker = default!;
    [Dependency] private SharedJobSystem _jobs = default!;
    [Dependency] private SharedMindSystem _minds = default!;
    [Dependency] private MobStateSystem _mobs = default!;
    [Dependency] private SharedCMChatSystem _chat = default!;
    [Dependency] private ISharedAdminLogManager _logs = default!;
    [Dependency] private IGameTiming _timing = default!;

    public override void Initialize()
    {
        SubscribeLocalEvent<PlayerSpawnCompleteEvent>(OnSpawn);
        SubscribeLocalEvent<RuMCFieldCommandComponent, ComponentStartup>(OnStartup);
        SubscribeLocalEvent<RuMCFieldCommandComponent, ComponentShutdown>(OnShutdown);
        SubscribeLocalEvent<RuMCFieldCommandComponent, PlayerDetachedEvent>(OnDetached);
        SubscribeLocalEvent<RuMCFieldCommandComponent, RuMCFieldCommandActionEvent>(OnOpen);
    }

    private JobPrototype? Job(EntityUid user)
        => _minds.TryGetMind(user, out var mind, out _) && _jobs.MindTryGetJob(mind, out var job) ? job : null;

    private bool IsCommander(EntityUid user)
        => !HasComp<CLFMemberComponent>(user) && Job(user) is { RoundSide: RoundJobSide.Govfor, RoundRole: "PlatoonCommander" };

    private void OnSpawn(PlayerSpawnCompleteEvent ev)
    {
        if (IsCommander(ev.Mob))
            EnsureComp<RuMCFieldCommandComponent>(ev.Mob);
    }

    private void OnStartup(Entity<RuMCFieldCommandComponent> ent, ref ComponentStartup args)
        => _actions.AddAction(ent, ref ent.Comp.Action, CommandAction);

    private void OnShutdown(Entity<RuMCFieldCommandComponent> ent, ref ComponentShutdown args)
    {
        ent.Comp.Panel?.Close();
        _actions.RemoveAction(ent.Owner, ent.Comp.Action);
    }

    private void OnDetached(Entity<RuMCFieldCommandComponent> ent, ref PlayerDetachedEvent args)
        => ent.Comp.Panel?.Close();

    internal bool Authorized(EntityUid user, ICommonSession session, bool cell)
        => session.AttachedEntity == user && !TerminatingOrDeleted(user) && HasComp<RuMCFieldCommandComponent>(user)
            && _mobs.IsAlive(user) && _blocker.CanInteract(user, user)
            && (cell ? _board.IsLeader(user) : IsCommander(user));

    private void OnOpen(Entity<RuMCFieldCommandComponent> ent, ref RuMCFieldCommandActionEvent args)
    {
        var cell = _board.IsLeader(ent);
        if (args.Handled || args.Performer != ent.Owner || !TryComp(ent, out ActorComponent? actor)
            || !Authorized(ent, actor.PlayerSession, cell))
            return;

        args.Handled = true;
        if (ent.Comp.Panel is { } previous)
        {
            previous.Close();
            return;
        }

        ent.Comp.Panel = new RuMCFieldCommandEui(this, ent, cell);
        _eui.OpenEui(ent.Comp.Panel, actor.PlayerSession);
    }

    private bool IsMember(EntityUid person, bool cell)
    {
        if (TerminatingOrDeleted(person) || !HasComp<ActorComponent>(person) || _mobs.IsDead(person))
            return false;

        return cell ? HasComp<CLFMemberComponent>(person)
            : !HasComp<CLFMemberComponent>(person) && Job(person)?.RoundSide == RoundJobSide.Govfor;
    }

    private IEnumerable<EntityUid> Members(bool cell)
    {
        var query = EntityQueryEnumerator<ActorComponent>();
        while (query.MoveNext(out var uid, out _))
        {
            if (IsMember(uid, cell))
                yield return uid;
        }
    }

    private bool TrySquad(EntityUid person, out Entity<SquadTeamComponent> squad)
    {
        squad = default;
        if (!TryComp(person, out SquadMemberComponent? member) || member.Squad is not { } uid
            || !TryComp(uid, out SquadTeamComponent? team) || !team.Members.Contains(person)
            || !string.Equals(team.Group, "GOVFOR", StringComparison.OrdinalIgnoreCase)
            || HasComp<CMUAuxiliarySquadComponent>(uid) || HasComp<SquadLeaderComponent>(person)
            || HasComp<CMUIFFRemovedComponent>(person))
            return false;

        squad = (uid, team);
        return true;
    }

    private string[] Teams(SquadTeamComponent squad)
        => squad.Fireteams.Fireteams.Select((team, i) =>
            Loc.GetString("cmu-overwatch-roster-group-fireteam", ("number", i + 1))
            + (string.IsNullOrWhiteSpace(team?.Nickname) ? "" : $" · {team.Nickname}")).ToArray();

    internal RuMCFieldCommandState Snapshot(bool cell, string feedback)
    {
        var state = new RuMCFieldCommandState { Cell = cell, Feedback = feedback };
        if (cell)
            state.CellTeams = _board.TeamNames.Order().ToArray();

        foreach (var member in Members(cell))
        {
            if (cell)
            {
                var (team, leader) = _board.Assignment(member);
                state.Members.Add(new(GetNetEntity(member), Name(member), "", team, leader, state.CellTeams));
            }
            else if (TrySquad(member, out var squad))
            {
                var teams = Teams(squad.Comp);
                var index = _tracker.CMUGetFireteam(member);
                state.Members.Add(new(GetNetEntity(member), Name(member), Name(squad.Owner),
                    index is { } i ? teams.ElementAtOrDefault(i) : null, HasComp<FireteamLeaderComponent>(member), teams));
            }
        }

        return state;
    }

    internal string Apply(Entity<RuMCFieldCommandComponent> user, bool cell, RuMCFieldCommandMessage msg)
    {
        if (msg.Operation == RuMCFieldOperation.Refresh)
            return "";

        if (msg.Text == null || msg.Text.Length > 240 || msg.Text.Any(char.IsControl))
            return Loc.GetString(msg.Operation == RuMCFieldOperation.Announce
                ? "rumc-field-invalid-text" : "rumc-insfor-invalid");

        var text = msg.Text.Trim();
        if (msg.Operation == RuMCFieldOperation.Announce)
        {
            if (_timing.CurTime < user.Comp.NextAnnouncement)
                return Loc.GetString("rumc-field-cooldown");

            if (text.Length == 0 || !_blocker.CanSpeak(user))
                return Loc.GetString("rumc-field-invalid");

            user.Comp.NextAnnouncement = _timing.CurTime + TimeSpan.FromSeconds(8);
            var message = Loc.GetString(cell ? "rumc-field-cell-message" : "rumc-field-gov-message",
                ("name", FormattedMessage.EscapeText(Name(user))), ("text", FormattedMessage.EscapeText(text)));
            foreach (var member in Members(cell))
                _chat.ChatMessageToOne(message, member, ChatChannel.Radio, colorOverride: Color.Gold);

            _logs.Add(LogType.Chat, $"{ToPrettyString(user)} announced to {(cell ? "CLF" : "GOVFOR")}: {text}");
            return Loc.GetString("rumc-field-sent");
        }

        var saved = msg.Operation switch
        {
            RuMCFieldOperation.Create => cell && !text.Contains('[') && _board.Create(text),
            RuMCFieldOperation.Disband => cell && _board.Remove(text),
            RuMCFieldOperation.Assign or RuMCFieldOperation.Promote or RuMCFieldOperation.Demote =>
                TryGetEntity(msg.Member, out var target) && IsMember(target.Value, cell)
                && ChangeTeam(user, target.Value, cell, msg.Operation, text),
            _ => false,
        };
        return Loc.GetString(saved ? "rumc-insfor-saved" : "rumc-insfor-invalid");
    }

    private bool ChangeTeam(EntityUid user, EntityUid target, bool cell, RuMCFieldOperation operation, string text)
    {
        var promote = operation == RuMCFieldOperation.Promote;
        var assign = operation == RuMCFieldOperation.Assign;
        if (cell)
        {
            var (current, leader) = _board.Assignment(target);
            if (assign ? text == (current ?? "") : current == null || current != text || leader == promote)
                return false;

            if (!_board.MoveMember(target, text.Length == 0 ? null : text, promote))
                return false;

            _logs.Add(LogType.RMCFireteam, $"{ToPrettyString(user)} {operation} {ToPrettyString(target)} in CLF team {text}");
        }
        else
        {
            if (!TrySquad(target, out var squad))
                return false;

            var index = Array.IndexOf(Teams(squad.Comp), text);
            if (index < 0 && text.Length != 0)
                return false;

            int? team = index < 0 ? null : index;
            var current = _tracker.CMUGetFireteam(target);
            if (assign)
            {
                if (team == current)
                    return false;
                _tracker.CMUMoveToFireteam(squad, target, team, user);
            }
            else
            {
                if (current == null || current != team || HasComp<FireteamLeaderComponent>(target) == promote)
                    return false;
                _tracker.CMUSetFireteamLeadership(squad, target, promote, user);
            }
        }

        var key = assign ? text.Length == 0 ? "rumc-field-removed" : "rumc-field-assigned"
            : promote ? "rumc-field-promoted" : "rumc-field-demoted";
        _chat.ChatMessageToOne(Loc.GetString(key, ("team", FormattedMessage.EscapeText(text))), target);
        return true;
    }
}

public sealed class RuMCFieldCommandEui(RuMCFieldCommandSystem system, Entity<RuMCFieldCommandComponent> user, bool cell)
    : BaseEui
{
    private string _feedback = "";

    public override void Opened() => StateDirty();

    public override void Closed() => user.Comp.Panel = null;

    public override EuiStateBase GetNewState()
        => system.Authorized(user, Player, cell) ? system.Snapshot(cell, _feedback) : new RuMCFieldCommandState();

    public override void HandleMessage(EuiMessageBase msg)
    {
        base.HandleMessage(msg);
        if (msg is not RuMCFieldCommandMessage command)
            return;
        if (!system.Authorized(user, Player, cell))
        {
            Close();
            return;
        }

        _feedback = system.Apply(user, cell, command);
        StateDirty();
    }
}
