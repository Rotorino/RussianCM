using System.Linq;
using Content.Shared.Mind.Components;
using Content.Shared.Paper;
using Content.Shared.Verbs;

namespace Content.Server.CMU14.Embassies;

public sealed partial class CMUEmbassySystem
{
    private bool Current(CMUEmbassyRegister.Offer offer) =>
        Mind(offer.Officer) == offer.Mind && MissionJob(offer.Officer, offer.Mission) &&
        _mobs.IsAlive(offer.Officer);

    private bool MissionJob(EntityUid user, string code) =>
        Job(user) == "RuCMJobEmbassyIntelligence" + code;

    private void Prune()
    {
        _book.Contacts.RemoveAll(c => !Current(c.Agreement) ||
            Mind(c.Source) != c.SourceMind || !_mobs.IsAlive(c.Source));
    }

    private void AgreementVerbs(Entity<PaperComponent> paper, ref GetVerbsEvent<Verb> args)
    {
        var user = args.User;
        if (Mind(user) is not { } mind || !_mobs.IsAlive(user) || Job(user) == null)
            return;

        if (_book.Offers.TryGetValue(paper.Owner, out var offer))
        {
            if (offer.Mind == mind)
            {
                Add(ref args, Loc.GetString("cmu-source-withdraw"), () => CloseOffer(paper));
                return;
            }

            Add(ref args, Loc.GetString("cmu-source-refuse"), () => CloseOffer(paper));
            Add(ref args, Loc.GetString("cmu-source-accept"), () =>
            {
                Prune();
                if (!Current(offer) || !_hands.IsHolding(user, paper.Owner) ||
                    !_book.TryAccept(paper.Owner, user, mind, paper.Comp.Content))
                {
                    Tell(user, "cmu-source-unavailable");
                    return;
                }

                var number = _book.Contacts[^1].Number;
                Lock(paper, paper.Comp.Content + "\n" + Loc.GetString("cmu-source-signed", ("id", number)));
                Tell(user, "cmu-source-help");
            });
            return;
        }

        if (!paper.Comp.EditingDisabled)
            Add(ref args, Loc.GetString("cmu-source-guide"), () => Tell(user, "cmu-source-instructions"));

        if (paper.Comp.EditingDisabled || Mission(user) is not { } mission)
            return;

        Add(ref args, Loc.GetString("cmu-source-offer"), () =>
        {
            Prune();
            if (paper.Comp.EditingDisabled || !_hands.IsHolding(user, paper.Owner) ||
                Mission(user) != mission || string.IsNullOrWhiteSpace(paper.Comp.Content) ||
                _book.Contacts.Count(c => c.Agreement.Mind == mind) >= CMUEmbassyRegister.SourceLimit)
            {
                Tell(user, "cmu-source-terms");
                return;
            }

            var terms = paper.Comp.Content + "\n" + Loc.GetString("cmu-source-disclosure");
            _book.Offers[paper.Owner] = new(user, mind, mission, terms);
            Lock(paper, terms);
            Tell(user, "cmu-source-deliver");
        });
    }

    private void CloseOffer(Entity<PaperComponent> paper)
    {
        if (_book.Offers.Remove(paper.Owner))
            Lock(paper, paper.Comp.Content + "\n" + Loc.GetString("cmu-source-closed"));
    }

    private void OnSelf(Entity<MindContainerComponent> ent, ref GetVerbsEvent<Verb> args)
    {
        var user = args.User;
        if (ent.Owner != user || !args.CanAccess || !args.CanInteract || args.Hands == null ||
            ent.Comp.Mind is not { } mind || !_mobs.IsAlive(user))
            return;

        Prune();
        if (Mission(user) != null)
        {
            var remaining = CMUEmbassyRegister.SpareForms - _book.Forms.GetValueOrDefault(mind);
            if (remaining > 0)
            {
                Add(ref args, Loc.GetString("cmu-source-blank", ("left", remaining)), () =>
                {
                    if (Mission(user) == null || _book.Forms.GetValueOrDefault(mind) >= CMUEmbassyRegister.SpareForms)
                        return;

                    _book.Forms[mind] = _book.Forms.GetValueOrDefault(mind) + 1;
                    var form = SpawnNextToOrDrop(Form, user);
                    _hands.TryPickupAnyHand(user, form);
                });
            }

            Add(ref args, Loc.GetString("cmu-copy-news"), () => Summary(user));
        }

        foreach (var contact in _book.Contacts)
        {
            if (!Participant(contact, user))
                continue;

            var number = contact.Number;
            Add(ref args, Loc.GetString("cmu-source-end", ("id", number)), () =>
            {
                if (Participant(contact, user) && _book.Contacts.Remove(contact))
                {
                    Tell(user, "cmu-source-closed");
                }
            });
        }
    }

    private bool Participant(CMUEmbassyRegister.Contact contact, EntityUid user) =>
        (contact.Source == user && Mind(user) == contact.SourceMind) ||
        (contact.Agreement.Officer == user && Mind(user) == contact.Agreement.Mind &&
         Mission(user) == contact.Agreement.Mission);

    // The paper is evidence, not a bearer token. Signals are collected at a terminal,
    // never sent to the other character's HUD or to a public radio channel.
    private void ContactVerbs(ref GetVerbsEvent<Verb> args)
    {
        var user = args.User;
        Prune();
        foreach (var contact in _book.Contacts)
        {
            if (!Participant(contact, user))
                continue;

            var previous = contact.MeetingRequestedBy;
            var key = previous == null ? "cmu-source-signal" :
                previous == user ? "cmu-source-cancel" : "cmu-source-read";
            Add(ref args, Loc.GetString(key, ("id", contact.Number)), () =>
            {
                if (_book.Contacts.Contains(contact) && Participant(contact, user) &&
                    contact.MeetingRequestedBy == previous)
                {
                    contact.MeetingRequestedBy = previous == null ? user : null;
                    Tell(user, previous == null ? "cmu-source-sent" : "cmu-source-cleared");
                }
            });
        }
    }
}
