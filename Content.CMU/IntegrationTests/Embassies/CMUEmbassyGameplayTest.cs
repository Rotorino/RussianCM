using System.Linq;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Embassies;
using Content.Server.Mind;
using Content.Shared.CMU14.WorldMarket;
using Content.Shared.Hands.EntitySystems;
using Content.Shared.Inventory;
using Content.Shared.Paper;
using Content.Shared.Roles;
using Content.Shared.Verbs;
using Robust.Shared.GameObjects;
using Robust.Shared.Localization;
using Content.Server.Power.Components;

namespace Content.IntegrationTests.CMU14.Embassies;

[TestFixture]
public sealed class CMUEmbassyRegisterTest
{
    [Test]
    public void RequestsCannotBeRepeatedOrCrossTheArchiveBoundary()
    {
        var book = new CMUEmbassyRegister();
        var project = new CityProject
        {
            Action = "RUMCActionHospital", Partner = "UPP", ExpiresAt = TimeSpan.MaxValue,
        };
        var now = TimeSpan.Zero;
        Assert.That(book.Register(project, "A", now), Is.Null);
        project.Rewarded = true;
        Assert.That(book.Register(project, "A", now), Is.Null);
        project.Partner = "";
        project.Action = "RUMCActionIntelHQ";
        Assert.That(book.Register(project, "A", now), Is.Null);
        project.Action = "RUMCActionHospital";
        var first = book.Register(project, "A", now)!;
        Assert.That(book.Register(project, "B", now), Is.Null);
        Assert.That(book.Request(first, false, "UA", now), Is.True);
        Assert.That(book.Request(first, true, "UA", now), Is.False);
        Assert.That(book.Request(first, false, "UPP", now), Is.True);
        now += TimeSpan.FromMinutes(5);
        var second = book.Register(project, "B", now)!;
        Assert.That(book.Request(second, true, "UA", now), Is.False);
        first.Freight.Requests.Clear();
        Assert.That(book.Request(first, false, "UA", now), Is.False);
        Assert.That(book.Request(second, true, "UA", now), Is.True);
        Assert.That(book.Request(first, true, "TWE", TimeSpan.FromMinutes(15)), Is.False);
    }

    [Test]
    public void ArchiveRespectsRefusalAndCannotYieldBothHalvesAfterShiftChange()
    {
        var row = new CMUEmbassyRegister.Shipment(1, "A", "B", TimeSpan.Zero);
        var empty = TimeSpan.Zero;
        var now = TimeSpan.FromMinutes(2);
        Assert.That(row.CanArchive(false, "UA", TimeSpan.FromSeconds(30), empty, empty), Is.False);
        Assert.That(row.CanArchive(true, "UA", now, empty, empty), Is.False);
        Assert.That(row.CanArchive(false, "UA", now, empty, empty), Is.True);
        row.Freight.Denied.Add("UA");
        Assert.That(row.CanArchive(false, "UA", now, empty, empty), Is.False);
        Assert.That(row.CanArchive(true, "TWE", now, empty, now), Is.True);
        row.Medicine.Archived.Add("TWE");
        Assert.That(row.CanArchive(true, "TWE", now, empty, now), Is.False);
        Assert.That(row.CanArchive(false, "UPP", now, now, empty), Is.False);
    }

    [Test]
    public void ConsentIsBoundToTermsAndBothParties()
    {
        var book = new CMUEmbassyRegister();
        for (var i = 1; i <= 5; i++)
            book.Offers.Add(new EntityUid(i), new(new EntityUid(10), new EntityUid(11), "UA", "terms"));

        bool Sign(int document, int person, string terms = "terms") =>
            book.TryAccept(new EntityUid(document), new EntityUid(person), new EntityUid(person + 1), terms);

        Assert.That(Sign(1, 10), Is.False);
        Assert.That(Sign(1, 20, "altered"), Is.False);
        Assert.That(Sign(1, 20), Is.True);
        Assert.That(Sign(1, 21), Is.False);
        Assert.That(Sign(2, 20), Is.False);
        Assert.That(Sign(2, 30), Is.True);
        Assert.That(Sign(3, 40), Is.True);
        Assert.That(Sign(4, 50), Is.False);
        book.Offers[new EntityUid(5)] = new(new EntityUid(60), new EntityUid(61), "TWE", "terms");
        Assert.That(Sign(5, 20), Is.True);
        book.Contacts.RemoveAt(0);
        Assert.That(Sign(4, 50), Is.True);
    }
}

[TestFixture]
public sealed class CMUEmbassyGameplayTest : GameTest
{
    private EntityUid Person(EntityUid body, string job)
    {
        var minds = Server.System<MindSystem>();
        var mind = minds.CreateMind(null);
        minds.TransferTo(mind, body, mind: mind.Comp);
        Server.System<SharedRoleSystem>().MindAddJobRole(mind, mind.Comp, silent: true, jobPrototype: job);
        return body;
    }

    private Verb? Find(EntityUid item, EntityUid user, string text) =>
        Server.System<SharedVerbSystem>().GetLocalVerbs(item, user, typeof(Verb)).SingleOrDefault(v => v.Text == text);

    [Test]
    public async Task OfferRequiresJobAndCredentialAndSourceCanWithdraw()
    {
        var map = await Pair.CreateTestMap();
        await Server.WaitAssertion(() =>
        {
            var hands = Server.System<SharedHandsSystem>();
            var loc = Server.ResolveDependency<ILocalizationManager>();
            var officer = Person(SSpawnAtPosition("CMMobHuman", map.GridCoords), "RuCMJobEmbassyIntelligenceUA");
            var source = Person(SSpawnAtPosition("CMMobHuman", map.GridCoords), "AU14JobCivilianNurse");
            var form = SSpawnAtPosition("RuCMEmbassyAgreement", map.GridCoords);
            var card = SSpawnAtPosition("RuCMEmbassyIntelIdUA", map.GridCoords);
            var offer = loc.GetString("cmu-source-offer");
            Assert.That(hands.TryPickupAnyHand(officer, form), Is.True);
            Server.System<PaperSystem>().SetContent(form, "Meet at the bar");
            Assert.That(Find(form, officer, offer), Is.Null);
            Assert.That(Server.System<InventorySystem>().TryEquip(officer, card, "id", force: true), Is.True);
            Find(form, officer, offer)!.Act!();
            Assert.That(SEntMan.GetComponent<PaperComponent>(form).EditingDisabled, Is.True);
            var sign = loc.GetString("cmu-source-accept");
            Assert.That(Find(form, officer, sign), Is.Null);
            Assert.That(hands.TryDrop(officer, form), Is.True);
            Assert.That(hands.TryPickupAnyHand(source, form), Is.True);
            Find(form, source, sign)!.Act!();
            Assert.That(Find(form, source, sign), Is.Null);
            var terminal = SSpawnAtPosition("AUDepartmentConsoleMedical", map.GridCoords);
            if (SEntMan.TryGetComponent<ApcPowerReceiverComponent>(terminal, out var power))
                power.Powered = true;
            var send = loc.GetString("cmu-source-signal", ("id", 1));
            var read = loc.GetString("cmu-source-read", ("id", 1));
            Find(terminal, source, send)!.Act!();
            Assert.That(Find(terminal, officer, read), Is.Not.Null);
            Assert.That(Find(terminal, source, read), Is.Null);
            Find(terminal, officer, read)!.Act!();
            Assert.That(Find(terminal, officer, read), Is.Null);
            var leave = loc.GetString("cmu-source-end", ("id", 1));
            Assert.That(Find(officer, officer, leave), Is.Not.Null);
            Assert.That(Find(officer, source, leave), Is.Null);
            Find(source, source, leave)!.Act!();
            Assert.That(Find(officer, officer, leave), Is.Null);
        });
    }

    [Test]
    public async Task RealCopiesRequireBothDepartmentsAndUninterruptedComparison()
    {
        var map = await Pair.CreateTestMap();
        EntityUid officer = default;
        EntityUid invoice = default;
        EntityUid spec = default;
        string compare = "";
        string verify = "";
        await Server.WaitAssertion(() =>
        {
            var hands = Server.System<SharedHandsSystem>();
            var loc = Server.ResolveDependency<ILocalizationManager>();
            compare = loc.GetString("cmu-copy-compare");
            verify = loc.GetString("cmu-copy-check");
            officer = Person(SSpawnAtPosition("CMMobHuman", map.GridCoords), "RuCMJobEmbassyIntelligenceUA");
            var card = SSpawnAtPosition("RuCMEmbassyIntelIdUA", map.GridCoords);
            Assert.That(Server.System<InventorySystem>().TryEquip(officer, card, "id", force: true), Is.True);
            var freight = SSpawnAtPosition("AUDepartmentConsoleLabor", map.GridCoords);
            var med = SSpawnAtPosition("AUDepartmentConsoleMedical", map.GridCoords);
            var project = new CityProject
            {
                Action = "RUMCActionHospital", Faction = "UPP", City = "test", Rewarded = true,
                ExpiresAt = TimeSpan.MaxValue,
            };
            SEntMan.EventBus.RaiseEvent(EventSource.Local, new CMUHospitalCompletedEvent(project, "TestCity"));
            EntityUid Collect(EntityUid desk, string job)
            {
                if (SEntMan.TryGetComponent<ApcPowerReceiverComponent>(desk, out var power))
                    power.Powered = true;
                var staff = Person(SSpawnAtPosition("CMMobHuman", map.GridCoords), job);
                var print = loc.GetString("cmu-copy-print", ("id", 1), ("count", 0));
                Assert.That(Find(desk, officer, print), Is.Null);
                var verb = Find(desk, staff, print);
                Assert.That(verb, Is.Not.Null, job);
                verb!.Act!();
                Assert.That(Find(desk, staff, print), Is.Null);
                var item = hands.EnumerateHeld(staff).Single();
                Assert.That(hands.TryDrop(staff, item), Is.True);
                Assert.That(hands.TryPickupAnyHand(officer, item), Is.True);
                return item;
            }

            invoice = Collect(freight, "AU14JobCivilianFreightSystemsSpecialist");
            spec = Collect(med, "AU14JobCivilianPhysician");
            Assert.That(SEntMan.GetComponent<PaperComponent>(invoice).Content, Does.Not.Contain("TestCity"));
            Assert.That(SEntMan.GetComponent<PaperComponent>(spec).Content, Does.Not.Contain("UPP"));
            Find(invoice, officer, compare)!.Act!();
            Assert.That(hands.TryDrop(officer, spec), Is.True);
        });

        await Pair.RunSeconds(7);
        await Server.WaitAssertion(() =>
        {
            Assert.That(Find(invoice, officer, verify), Is.Null);
            Assert.That(Server.System<SharedHandsSystem>().TryPickupAnyHand(officer, spec), Is.True);
            Find(invoice, officer, compare)!.Act!();
        });
        await Pair.RunSeconds(7);
        await Server.WaitAssertion(() =>
        {
            Assert.That(Find(invoice, officer, verify), Is.Not.Null);
            Assert.That(Find(spec, officer, verify), Is.Not.Null);
            Assert.That(SEntMan.GetComponent<PaperComponent>(invoice).Content, Does.Contain("TestCity"));
            Server.System<PaperSystem>().SetContent(spec, "changed");
            Assert.That(Find(spec, officer, verify), Is.Null);
        });
    }
}
