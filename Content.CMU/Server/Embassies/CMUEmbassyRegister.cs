using Content.Shared.CMU14.WorldMarket;

namespace Content.Server.CMU14.Embassies;

// Kept server-side. Neither the other half of a receipt nor the parties to an
// agreement belong on a replicated paper component.
public sealed class CMUEmbassyRegister
{
    public const int SourceLimit = 3;
    public const int SpareForms = 5;
    private TimeSpan _next;
    private int _serial;
    private int _alias;

    public readonly List<Shipment> Shipments = new();
    public readonly List<Contact> Contacts = new();
    public readonly Dictionary<EntityUid, Offer> Offers = new();
    public readonly Dictionary<EntityUid, int> Forms = new();

    public sealed record Offer(EntityUid Officer, EntityUid Mind, string Mission, string Terms);

    public sealed class Contact(int number, EntityUid form, Offer offer, EntityUid source, EntityUid sourceMind)
    {
        public readonly int Number = number;
        public readonly EntityUid Form = form;
        public readonly Offer Agreement = offer;
        public readonly EntityUid Source = source;
        public readonly EntityUid SourceMind = sourceMind;
        public EntityUid? MeetingRequestedBy;
    }

    public bool TryAccept(EntityUid form, EntityUid source, EntityUid mind, string content)
    {
        if (!Offers.TryGetValue(form, out var offer) || offer.Terms != content ||
            offer.Mind == mind || offer.Officer == source)
            return false;

        var count = 0;
        foreach (var contact in Contacts)
        {
            if (contact.Agreement.Mind != offer.Mind)
                continue;

            if (contact.SourceMind == mind || ++count >= SourceLimit)
                return false;
        }

        Offers.Remove(form);
        Contacts.Add(new Contact(++_alias, form, offer, source, mind));
        return true;
    }

    public sealed class Shipment(int number, string city, string payer, TimeSpan created)
    {
        public readonly int Number = number;
        public readonly string City = city;
        public readonly string Payer = payer;
        public readonly TimeSpan Created = created;
        public readonly HashSet<string> Applied = new();
        public readonly Window Freight = new();
        public readonly Window Medicine = new();
        public bool Open(TimeSpan now) => now < Created + TimeSpan.FromMinutes(15);
        public Window Desk(bool medical) => medical ? Medicine : Freight;

        public bool CanArchive(bool medical, string mission, TimeSpan now, TimeSpan lastMedical, TimeSpan lastFreight)
        {
            var delay = TimeSpan.FromSeconds(90);
            var desk = Desk(medical);
            if (!Open(now) || desk.Printed || desk.Denied.Contains(mission) ||
                desk.Archived.Contains(mission) || now - Created < delay)
                return false;

            // Even after a staffing change the archive cannot supply both halves.
            return medical
                ? now - lastMedical >= delay && now - lastFreight < delay && Freight.Archived.Count == 0
                : now - lastFreight >= delay && Medicine.Archived.Count == 0;
        }
    }

    public sealed class Window
    {
        public bool Printed;
        public readonly HashSet<string> Requests = new();
        public readonly HashSet<string> Denied = new();
        public readonly HashSet<string> Archived = new();
    }

    public Shipment? Register(CityProject project, string city, TimeSpan now)
    {
        if (project.Action != "RUMCActionHospital" || !project.Rewarded ||
            project.Partner.Length != 0 || project.ExpiresAt <= now || now < _next)
            return null;

        _next = now + TimeSpan.FromMinutes(5);
        var shipment = new Shipment(++_serial, city, project.Faction, now);
        Shipments.Add(shipment);
        return shipment;
    }

    public bool Request(Shipment shipment, bool medical, string mission, TimeSpan now)
    {
        var desk = shipment.Desk(medical);
        if (!shipment.Open(now) || desk.Printed || shipment.Applied.Contains(mission))
            return false;

        foreach (var row in Shipments)
        {
            if (row.Open(now) && (row.Medicine.Requests.Contains(mission) || row.Freight.Requests.Contains(mission)))
                return false;
        }

        shipment.Applied.Add(mission);
        return desk.Requests.Add(mission);
    }
}
