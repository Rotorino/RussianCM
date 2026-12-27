using Content.Shared.CMU14.Threats.Mobs.CLF;
using Content.Shared.Humanoid;
using Content.Shared.Interaction;
using Content.Shared.Mind;
using Content.Shared.Mind.Components;
using Content.Shared.Mobs.Systems;
using Content.Shared.Popups;
using Content.Shared.Roles;
using Content.Shared.Roles.Jobs;
using Content.Shared.Verbs;

namespace Content.Server.CMU14.Insurgency;

public sealed partial class CMUClfInspectionSystem : EntitySystem
{
    [Dependency] private SharedInteractionSystem _interaction = default!;
    [Dependency] private SharedJobSystem _jobs = default!;
    [Dependency] private SharedMindSystem _minds = default!;
    [Dependency] private MobStateSystem _states = default!;
    [Dependency] private SharedPopupSystem _popup = default!;

    public override void Initialize()
    {
        SubscribeLocalEvent<GetVerbsEvent<Verb>>(OnVerbs);
    }

    private bool CanInspect(EntityUid user, EntityUid body) =>
        _states.IsDead(body) && _states.IsAlive(user) &&
        _minds.TryGetMind(user, out var mind, out _) && _jobs.MindTryGetJob(mind, out var job) &&
        job.RoundRole == "IntelOfficer" && _interaction.InRangeUnobstructed(user, body);

    private void OnVerbs(GetVerbsEvent<Verb> args)
    {
        var body = args.Target;
        if (!HasComp<HumanoidProfileComponent>(body))
            return;
        var user = args.User;
        if (!args.CanAccess || !args.CanInteract || !CanInspect(user, body))
            return;

        args.Verbs.Add(new Verb
        {
            Text = Loc.GetString("cmu-clf-inspect"),
            Act = () =>
            {
                if (!CanInspect(user, body))
                    return;

                var marked = HasComp<CLFMemberComponent>(body);
                var result = Loc.GetString(marked ? "cmu-clf-marked" : "cmu-clf-unmarked");
                if (marked && TryComp(body, out MindContainerComponent? container) &&
                    _jobs.MindTryGetJob(container.Mind ?? container.LastMind, out JobPrototype? job) &&
                    job.RoundForce == "CLF")
                    result = Loc.GetString("cmu-clf-identified", ("role", job.LocalizedName));

                _popup.PopupEntity(result, body, user);
            },
        });
    }
}
