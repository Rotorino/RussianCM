using Content.Server.Ghost.Roles.Components;
using Content.Server.Chat.Managers;
using Content.Server.CMU14.Threats;
using Content.Shared.CMU14.Threats;
using Content.Shared.Roles;
using Content.Shared.Roles.Components;
using Robust.Shared.Player;
using Robust.Shared.Prototypes;
using Robust.Shared.Random;
using Robust.Shared.Utility;

namespace Content.Server.Ghost.Roles;

public sealed partial class GhostRoleSystem
{
    [Dependency] private IChatManager _forceChat = default!;

    private ForceInterestSystem ForceCommitments => EntityManager.System<ForceInterestSystem>();

    internal bool TryEnterForceRaffle(ICommonSession player, HashSet<EntityUid> bodies)
    {
        var candidates = new List<uint>();
        foreach (var body in bodies)
        {
            if (TerminatingOrDeleted(body) || EntityManager.IsQueuedForDeletion(body) ||
                !TryComp<GhostRoleComponent>(body, out var role) || role.Taken || role.RaffleConfig == null ||
                !_ghostRoles.TryGetValue(role.Identifier, out var current) || current.Owner != body ||
                HasCallInWinner(body) || !CanRequestGhostRole(player, current))
                continue;
            candidates.Add(role.Identifier);
        }

        if (candidates.Count == 0)
            return false;

        var selected = _random.Pick(candidates);
        JoinRaffle(player, selected);
        if (!_ghostRoleRaffles.TryGetValue(selected, out var draw) || !draw.Comp.CurrentMembers.Contains(player))
            return false;

        _forceChat.DispatchServerMessage(player, Loc.GetString("cmu-force-interest-auto-entered",
            ("role", _ghostRoles[selected].Comp.RoleName)));
        return true;
    }

    internal bool CanChooseForceBody(ICommonSession session, EntityUid body) =>
        TryComp(body, out GhostRoleComponent? role) && CanRequestGhostRole(session) &&
        MetaData(body).EntityPrototype is { } prototype && CanJoinForceRole(session, prototype.ID, role.JobProto);

    /// <summary>Hides a staged body until the deployment has assigned its volunteers.</summary>
    internal void HoldForceRole(EntityUid body)
    {
        EnsureComp<PendingForceRoleComponent>(body);
        if (TryComp<GhostRoleComponent>(body, out var role))
            UnregisterGhostRole((body, role));
    }

    internal void ReleaseForceRole(EntityUid body)
    {
        RemComp<PendingForceRoleComponent>(body);
        if (TryComp<GhostRoleComponent>(body, out var role)
            && role.LifeStage == ComponentLifeStage.Running
            && !IsControlledGhostRole(body))
            RegisterGhostRole((body, role));
    }

    private bool IsPendingForceRole(EntityUid body) => HasComp<PendingForceRoleComponent>(body);

    // the force only takes people who pass this later, so the threat vote has to hold the same people
    public bool CanPlayForceJob(ICommonSession player, ProtoId<JobPrototype> job)
    {
        List<ProtoId<JobPrototype>> jobs = [job];
        if (_ban.GetRoleBans(player.UserId) == null || _ban.IsRoleBanned(player, jobs))
            return false;

        return IsRoleAllowed(player, jobs, null, null);
    }

    /// <summary>Checks the same session, ban and playtime rules before a force body exists.</summary>
    public bool CanJoinForceRole(ICommonSession player, EntProtoId body, ProtoId<JobPrototype>? fallbackJob)
    {
        if (!CanRequestGhostRole(player) || !ProtoMan.TryIndex(body, out var prototype))
            return false;

        var jobs = new List<ProtoId<JobPrototype>>();
        var antags = new List<ProtoId<AntagPrototype>>();
        prototype.TryComp<GhostRoleComponent>(out var ghostRole, Factory);
        if (fallbackJob is { } fallback)
            jobs.Add(fallback);

        // A body that keeps its own ghost role grants that job and its mind roles even in a voted seat.
        var checkBodyRole = fallbackJob == null
            || prototype.TryComp<CMUThreatBodyOptionsComponent>(out var options, Factory) && options.KeepGhostRole;
        if (checkBodyRole && ghostRole != null)
        {
            if (ghostRole.JobProto is { } job && !jobs.Contains(job))
                jobs.Add(job);

            foreach (var id in ghostRole.MindRoles)
            {
                if (!ProtoMan.TryIndex(id, out var mindRole) ||
                    !mindRole.TryComp<MindRoleComponent>(out var role, Factory))
                    continue;

                if (role.JobPrototype is { } mindJob)
                    jobs.Add(mindJob);
                if (role.AntagPrototype is { } antag)
                    antags.Add(antag);
            }
        }

        if ((jobs.Count > 0 || antags.Count > 0) && _ban.GetRoleBans(player.UserId) == null)
            return false;

        return !_ban.IsRoleBanned(player, jobs) && !_ban.IsRoleBanned(player, antags) &&
            IsRoleAllowed(player, jobs, antags, ghostRole?.Requirements);
    }
}
