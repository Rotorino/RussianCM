using Content.Shared.CMU14.Threats.Mobs.CLF;
using Content.Shared.Mind;
using Content.Shared.Popups;
using Content.Shared.Roles.Jobs;
using Content.Shared.Verbs;

namespace Content.Shared._RMC14.Intel.Tech;

public sealed partial class TechSystem
{
    [Dependency] private SharedMindSystem _minds = default!;
    [Dependency] private SharedJobSystem _jobs = default!;
    [Dependency] private SharedPopupSystem _popup = default!;

    private void InitializeCellSupport()
    {
        if (_net.IsServer)
            SubscribeLocalEvent<TechControlConsoleComponent, GetVerbsEvent<Verb>>(OnSupportVerbs);
    }

    private bool IsCellLeader(EntityUid user) =>
        HasComp<CLFMemberComponent>(user) && _minds.TryGetMind(user, out var mind, out _) &&
        _jobs.MindTryGetJobId(mind, out var job) && job?.Id == "AU14JobCLFCellLeader";

    private void OnSupportVerbs(Entity<TechControlConsoleComponent> ent, ref GetVerbsEvent<Verb> args)
    {
        if (ent.Comp.Team != Team.CLF || !args.CanAccess || !args.CanInteract || !IsCellLeader(args.User))
            return;

        var user = args.User;
        var tree = _intel.EnsureTechTree(Team.CLF).Owner;
        var open = HasComp<CMUOpenCellSupportComponent>(tree);
        args.Verbs.Add(new Verb
        {
            Text = Loc.GetString(open ? "cmu-support-restrict" : "cmu-support-open"),
            Act = () =>
            {
                if (!IsCellLeader(user) || ent.Comp.Team != Team.CLF || Deleted(tree))
                    return;
                if (open)
                    RemComp<CMUOpenCellSupportComponent>(tree);
                else
                    EnsureComp<CMUOpenCellSupportComponent>(tree);
                _popup.PopupEntity(Loc.GetString(open ? "cmu-support-restricted" : "cmu-support-opened"), ent, user);
            },
        });
    }

    private bool CanCallCellSupport(EntityUid user)
    {
        if (HasComp<CLFMemberComponent>(user) && HasComp<CMUOpenCellSupportComponent>(_intel.EnsureTechTree(Team.CLF).Owner))
            return true;

        if (HasComp<CLFMemberComponent>(user) &&
            _minds.TryGetMind(user, out var mind, out _) &&
            _jobs.MindTryGetJobId(mind, out var job) &&
            job?.Id is "AU14JobCLFCellLeader" or "AU14JobCLFRadioOperator" or "AU14JobCLFPhysician")
            return true;

        _popup.PopupEntity(Loc.GetString("cmu-tech-cell-call-in-restricted"), user, user);
        return false;
    }
}

[RegisterComponent]
public sealed partial class CMUOpenCellSupportComponent : Component;
