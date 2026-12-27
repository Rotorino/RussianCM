using Content.Shared.CMU14.Embassies;
using Content.Shared.DoAfter;
using Content.Shared.Paper;
using Content.Shared.Verbs;
using static Content.Server.CMU14.Embassies.CMUEmbassyRegister;

namespace Content.Server.CMU14.Embassies;

public sealed partial class CMUEmbassySystem
{
    private sealed record Copy(Shipment Row, bool Medical, string Original, bool Certified = false);
    private readonly Dictionary<EntityUid, Copy> _copies = new();
    [Dependency] private MetaDataSystem _meta = default!;

    private void Print(EntityUid user, Shipment row, bool medical)
    {
        var uid = SpawnNextToOrDrop("CMPaper", user);
        var title = Loc.GetString(medical ? "cmu-copy-spec" : "cmu-copy-invoice", ("id", row.Number));
        var content = title + "\n" + Loc.GetString("cmu-copy-time", ("time", row.Created.ToString(@"hh\:mm\:ss"))) + "\n" + (medical
            ? Loc.GetString("cmu-copy-destination", ("city", row.City))
            : Loc.GetString("cmu-copy-payer", ("payer", row.Payer)));
        _meta.SetEntityName(uid, title);
        Lock((uid, Comp<PaperComponent>(uid)), content);
        _copies.Add(uid, new(row, medical, content));
        _hands.TryPickupAnyHand(user, uid);
    }

    private void CopyVerbs(Entity<PaperComponent> paper, ref GetVerbsEvent<Verb> args)
    {
        var user = args.User;
        var first = paper.Owner;
        if (_copies.TryGetValue(first, out var copy) && copy.Certified && copy.Original == paper.Comp.Content)
        {
            Add(ref args, Loc.GetString("cmu-copy-check"), () => Tell(user, "cmu-copy-valid"));
            return;
        }

        if (Mission(user) == null)
            return;

        foreach (var second in _hands.EnumerateHeld(user))
        {
            if (second == first || !HasComp<PaperComponent>(second))
                continue;

            Add(ref args, Loc.GetString("cmu-copy-compare"), () =>
            {
                var action = new DoAfterArgs(EntityManager, user, 6f, new CMUCompareCopiesEvent(), first, first, second)
                {
                    BreakOnMove = true,
                    BreakOnDamage = true,
                    NeedHand = true,
                    AttemptFrequency = AttemptFrequency.EveryTick,
                };
                if (_after.TryStartDoAfter(action))
                    _popup.PopupEntity(Loc.GetString("cmu-copy-visible"), user);
            });
            break;
        }
    }

    private bool HoldingPair(EntityUid user, EntityUid first, EntityUid? second) =>
        second is { } other && other != first && _hands.IsHolding(user, first) &&
        _hands.IsHolding(user, other) && Mission(user) != null && _mobs.IsAlive(user);

    private void Check(Entity<PaperComponent> paper, ref DoAfterAttemptEvent<CMUCompareCopiesEvent> args)
    {
        if (!HoldingPair(args.DoAfter.Args.User, paper.Owner, args.DoAfter.Args.Used))
            args.Cancel();
    }

    private void Finish(Entity<PaperComponent> paper, ref CMUCompareCopiesEvent args)
    {
        if (args.Cancelled || args.Handled || args.Used is not { } second ||
            !HoldingPair(args.User, paper.Owner, second))
            return;

        args.Handled = true;
        if (!_copies.TryGetValue(paper.Owner, out var a) || !_copies.TryGetValue(second, out var b) ||
            a.Row != b.Row || a.Medical == b.Medical || a.Certified || b.Certified ||
            paper.Comp.Content != a.Original || !TryComp<PaperComponent>(second, out var other) ||
            other.Content != b.Original)
        {
            Tell(args.User, "cmu-copy-mismatch");
            return;
        }

        var fact = Loc.GetString("cmu-copy-fact", ("id", a.Row.Number),
            ("city", a.Row.City), ("payer", a.Row.Payer));
        Certify(paper, a, fact);
        Certify((second, other), b, fact);
        Tell(args.User, "cmu-copy-done");
    }

    private void Certify(Entity<PaperComponent> paper, Copy copy, string fact)
    {
        var content = copy.Original + "\n\n" + fact;
        _copies[paper.Owner] = copy with { Certified = true, Original = content };
        Lock(paper, content);
    }
}
