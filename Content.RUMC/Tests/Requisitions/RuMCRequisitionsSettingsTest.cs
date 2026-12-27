#nullable enable
using Content.IntegrationTests.Fixtures;
using Content.Server._RuMC14.Requisitions;
using Content.Server.CMU14.Round;
using Content.Shared._RMC14.Requisitions;
using Content.Shared._RMC14.Requisitions.Components;
using Content.Shared._RMC14.Vendors;
using Content.Shared._RuMC14.Requisitions;
using Content.Shared.CMU14.util;
using Content.Shared.Storage.Components;
using Robust.Shared.Prototypes;

namespace Content.IntegrationTests._RuMC14.Requisitions;

[TestOf(typeof(RuMCRequisitionsSettingsSystem))]
public sealed class RuMCRequisitionsSettingsTest : GameTest
{
    [TestPrototypes]
    private const string Prototypes = @"
- type: entity
  id: RuMCTestRequisitionsItemA

- type: entity
  id: RuMCTestRequisitionsItemB

- type: entity
  id: RuMCTestRequisitionsItemC

- type: rumcRequisitions
  id: RuMCTestRequisitionsPlatoon
  exclude:
  - RuMCTestRequisitionsItemA
  entries:
    RuMCTestRequisitionsItemB:
      cost: 100

- type: rumcRequisitions
  id: RuMCTestRequisitionsFaction
  entries:
    RuMCTestRequisitionsItemB:
      cost: 1500
      maxStock: 2
    RuMCTestRequisitionsItemC:
      roundLimit: 1
  rules:
  - delay: 30m
    categories:
    - RuMCTestCategory
    prefixes:
    - RuMCTestRequisitionsItemA
  - delay: 60m
    contains:
    - RequisitionsItem
";

    private static readonly ProtoId<RuMCRequisitionsPrototype> Platoon = "RuMCTestRequisitionsPlatoon";
    private static readonly ProtoId<RuMCRequisitionsPrototype> Faction = "RuMCTestRequisitionsFaction";

    [SidedDependency(Side.Server)] private readonly RuMCRequisitionsSettingsSystem _system = null!;
    [SidedDependency(Side.Server)] private readonly PlatoonSpawnRuleSystem _platoons = null!;
    [SidedDependency(Side.Server)] private readonly IComponentFactory _factory = null!;

    private RuMCRequisitionsSettings Settings() => new(new[] { SProtoMan.Index(Platoon), SProtoMan.Index(Faction) });

    [Test]
    [RunOnSide(Side.Server)]
    public void ExcludesItemsAndOverridesOnlySetFields()
    {
        var a = new RequisitionsEntry { Crate = "RuMCTestRequisitionsItemA", Cost = 100 };
        var b = new RequisitionsEntry { Crate = "RuMCTestRequisitionsItemB", Cost = 600 };
        var c = new RequisitionsEntry { Crate = "RuMCTestRequisitionsItemC", Cost = 250 };
        var otherA = new RequisitionsEntry { Crate = "RuMCTestRequisitionsItemA", Cost = 100 };
        var defaults = new RequisitionsEntry { Crate = "RuMCTestRequisitionsItemC", Cost = 250 };
        var faction = new RequisitionsCategory
        {
            Name = Loc.GetString("cmu-asrs-category-faction-requisitions"),
            Entries = new List<RequisitionsEntry> { a, b, c },
        };
        var other = new RequisitionsCategory { Name = "Other", Entries = new List<RequisitionsEntry> { otherA } };
        _system.Apply(new List<RequisitionsCategory> { faction, other }, Settings());

        Assert.Multiple(() =>
        {
            Assert.That(faction.Entries, Is.EqualTo(new[] { b, c }));
            Assert.That(other.Entries, Is.EqualTo(new[] { otherA }));

            // The platoon wins
            Assert.That(b.Cost, Is.EqualTo(100));
            Assert.That(b.MaxStock, Is.EqualTo(defaults.MaxStock));

            Assert.That(c.RoundLimit, Is.EqualTo(1));
            Assert.That(c.Cost, Is.EqualTo(250));
            Assert.That(c.MaxStock, Is.EqualTo(defaults.MaxStock));
            Assert.That(c.StartingStock, Is.EqualTo(defaults.StartingStock));
            Assert.That(c.StockReplenishDelay, Is.EqualTo(defaults.StockReplenishDelay));
            Assert.That(c.StockReplenishAmount, Is.EqualTo(defaults.StockReplenishAmount));
        });
    }

    [Test]
    [RunOnSide(Side.Server)]
    public void FirstMatchingRuleWins()
    {
        var settings = Settings();
        Assert.Multiple(() =>
        {
            Assert.That(settings.GetRuleDelay("Other", "RuMCTestRequisitionsItemA"), Is.EqualTo(TimeSpan.FromMinutes(30)));
            Assert.That(settings.GetRuleDelay("Other", "RuMCTestRequisitionsItemB"), Is.EqualTo(TimeSpan.FromMinutes(60)));
            Assert.That(settings.GetRuleDelay("RuMCTestCategory", "Other"), Is.EqualTo(TimeSpan.FromMinutes(30)));
            Assert.That(settings.GetRuleDelay("Other", "Other"), Is.Null);
        });
    }

    /// <summary>
    ///     Settings must name a real faction or platoon, and every configured order must be sold by it.
    /// </summary>
    [Test]
    [RunOnSide(Side.Server)]
    public void ConfiguredOrdersAreSold()
    {
        using var scope = Assert.EnterMultipleScope();

        foreach (var settings in SProtoMan.EnumeratePrototypes<RuMCRequisitionsPrototype>())
        {
            if (Pair.IsTestPrototype(settings))
                continue;

            var vendorItems = new HashSet<EntProtoId>();
            var orders = new HashSet<EntProtoId>();
            foreach (var platoon in SProtoMan.EnumeratePrototypes<PlatoonPrototype>())
            {
                if (settings.ID is not ("govfor" or "opfor") && settings.ID != platoon.ID)
                    continue;

                AddVendorItems(platoon, vendorItems);
                if (SProtoMan.TryIndex<EntityPrototype>(platoon.Reqlist, out var catalog) &&
                    catalog.TryComp(out RequisitionsComputerComponent? computer, _factory))
                    AddCatalogOrders(computer, orders);
            }

            foreach (var proto in SProtoMan.EnumeratePrototypes<EntityPrototype>())
            {
                if (!proto.Abstract &&
                    proto.TryComp(out RequisitionsComputerComponent? console, _factory) &&
                    console.Faction == settings.ID)
                    AddCatalogOrders(console, orders);
            }

            Assert.That(orders, Is.Not.Empty, $"{settings.ID} is not a faction or platoon.");

            foreach (var id in settings.Exclude)
            {
                Assert.That(vendorItems, Does.Contain(id),
                    $"{settings.ID} excludes {id}, but its vendors do not sell it. Remove it from exclude.");
            }

            foreach (var id in settings.SplitCrates)
            {
                Assert.That(orders, Does.Contain(id),
                    $"{settings.ID} splits {id}, but does not sell it. Remove it from splitCrates.");
            }

            foreach (var (id, entry) in settings.Entries)
            {
                Assert.That(vendorItems.Contains(id) || orders.Contains(id),
                    $"{settings.ID} tunes {id}, but does not sell it. Remove it from entries.");
                Assert.That(entry.Cost is null or > 0,
                    $"{settings.ID} sets {id} cost to {entry.Cost}. Cost must be above 0.");
                Assert.That(settings.Exclude, Does.Not.Contain(id),
                    $"{settings.ID} both excludes and tunes {id}. Keep only one.");
            }
        }
    }

    private void AddVendorItems(PlatoonPrototype platoon, HashSet<EntProtoId> items)
    {
        foreach (var marker in new[] { PlatoonMarkerClass.ReqVend, PlatoonMarkerClass.ReqEquipment })
        {
            if (!_platoons.TryResolvePlatoonVendor(platoon, marker, out var id) ||
                !SProtoMan.TryIndex(id, out var proto) ||
                !proto.TryComp(out CMAutomatedVendorComponent? vendor, _factory))
                continue;

            items.UnionWith(vendor.Sections.SelectMany(section => section.Entries).Select(entry => entry.Id));
        }
    }

    /// <summary>
    ///     Crates and their contents.
    /// </summary>
    private void AddCatalogOrders(RequisitionsComputerComponent computer, HashSet<EntProtoId> orders)
    {
        foreach (var order in computer.Categories.SelectMany(category => category.Entries))
        {
            orders.Add(order.Crate);
            if (!SProtoMan.TryIndex(order.Crate, out var crate) ||
                !crate.TryComp(out StorageFillComponent? fill, _factory))
                continue;

            orders.UnionWith(fill.Contents.Where(spawn => spawn.PrototypeId != null).Select(spawn => spawn.PrototypeId!.Value));
        }
    }
}
