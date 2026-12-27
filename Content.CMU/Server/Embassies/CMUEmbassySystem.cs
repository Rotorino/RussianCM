using Content.Shared.CMU14.Ambassador;
using Content.Shared.CMU14.ColonyEconomy;
using Content.Shared.CMU14.Embassies;
using Content.Shared.DoAfter;
using Content.Shared.GameTicking;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Inventory;
using Content.Shared.Mind.Components;
using Content.Shared.Mobs.Systems;
using Content.Shared.Paper;
using Content.Shared.Popups;
using Content.Shared.Power.EntitySystems;
using Content.Shared.Roles.Jobs;
using Content.Shared.Verbs;
using Robust.Shared.Timing;

namespace Content.Server.CMU14.Embassies;

public sealed partial class CMUEmbassySystem : EntitySystem
{
    [Dependency] private SharedHandsSystem _hands = default!;
    [Dependency] private SharedJobSystem _jobs = default!;
    [Dependency] private InventorySystem _inventory = default!;
    [Dependency] private SharedPopupSystem _popup = default!;
    [Dependency] private MobStateSystem _mobs = default!;
    [Dependency] private PaperSystem _paper = default!;
    [Dependency] private SharedDoAfterSystem _after = default!;
    [Dependency] private SharedPowerReceiverSystem _power = default!;
    [Dependency] private IGameTiming _time = default!;

    private const string Form = "RuCMEmbassyAgreement";
    private CMUEmbassyRegister _book = new();

    public override void Initialize()
    {
        base.Initialize();
        SubscribeLocalEvent<RoundRestartCleanupEvent>(Reset);
        SubscribeLocalEvent<CMUHospitalCompletedEvent>(OnHospital);
        SubscribeLocalEvent<AmbassadorConsoleComponent, GetVerbsEvent<Verb>>(OnSponsor);
        SubscribeLocalEvent<DepartmentConsoleComponent, GetVerbsEvent<Verb>>(OnDesk);
        SubscribeLocalEvent<MindContainerComponent, GetVerbsEvent<Verb>>(OnSelf);
        SubscribeLocalEvent<MindContainerComponent, PaperWriteAttemptEvent>(OnWrite);
        SubscribeLocalEvent<PaperComponent, GetVerbsEvent<Verb>>(OnPaper);
        SubscribeLocalEvent<PaperComponent, CMUCompareCopiesEvent>(Finish);
        SubscribeLocalEvent<PaperComponent, DoAfterAttemptEvent<CMUCompareCopiesEvent>>(Check);
    }

    private void Reset(RoundRestartCleanupEvent ev)
    {
        _book = new();
        _copies.Clear();
        _nextCheck = default;
        _lastMedical = _lastFreight = default;
    }

    private EntityUid? Mind(EntityUid user) =>
        TryComp<MindContainerComponent>(user, out var container) ? container.Mind : null;

    private string? Job(EntityUid user) =>
        _jobs.MindTryGetJobId(Mind(user), out var job) ? job?.Id : null;

    private string? Mission(EntityUid user)
    {
        var code = Job(user) switch
        {
            "RuCMJobEmbassyIntelligenceCCA" => "CCA",
            "RuCMJobEmbassyIntelligenceICSC" => "ICSC",
            "RuCMJobEmbassyIntelligenceTWE" => "TWE",
            "RuCMJobEmbassyIntelligenceUA" => "UA",
            "RuCMJobEmbassyIntelligenceUPP" => "UPP",
            _ => null,
        };

        return code != null && _inventory.TryGetSlotEntity(user, "id", out var card) &&
            card is { } id && MetaData(id).EntityPrototype?.ID == "RuCMEmbassyIntelId" + code
                ? code : null;
    }

    private void Tell(EntityUid user, string key) =>
        _popup.PopupEntity(Loc.GetString(key), user, user);

    private static void Add(ref GetVerbsEvent<Verb> args, string text, Action act)
    {
        args.Verbs.Add(new Verb { Text = text, Act = act });
    }

    private void OnPaper(Entity<PaperComponent> paper, ref GetVerbsEvent<Verb> args)
    {
        var user = args.User;
        if (!args.CanAccess || !args.CanInteract || !args.CanComplexInteract || args.Hands == null || !_hands.IsHolding(user, paper.Owner))
            return;

        if (MetaData(paper.Owner).EntityPrototype?.ID == Form)
            AgreementVerbs(paper, ref args);
        else
            CopyVerbs(paper, ref args);
    }

    private void OnWrite(Entity<MindContainerComponent> user, ref PaperWriteAttemptEvent args)
    {
        // An editing window can remain open across a handoff or sealing.
        if ((_copies.ContainsKey(args.Paper) || MetaData(args.Paper).EntityPrototype?.ID == Form)
            && TryComp<PaperComponent>(args.Paper, out var paper) && paper.EditingDisabled)
            args.Cancelled = true;
    }

    private void Lock(Entity<PaperComponent> paper, string content)
    {
        paper.Comp.Mode = PaperComponent.PaperAction.Read;
        paper.Comp.EditingDisabled = true;
        _paper.SetContent(paper, content);
    }
}
