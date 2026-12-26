using System.Linq;
using Content.Server.CMU14.Round;
using Content.Shared._RMC14.Requisitions;
using Content.Shared._RMC14.Requisitions.Components;
using Content.Shared._RuMC14.Requisitions;
using Content.Shared.CMU14.Requisitions;
using Robust.Shared.Prototypes;

namespace Content.Server._RuMC14.Requisitions;

/// <summary>
///     Applies <see cref="RuMCRequisitionsPrototype"/> to ASRS catalogs.
/// </summary>
public sealed partial class RuMCRequisitionsSettingsSystem : EntitySystem
{
    [Dependency] private IPrototypeManager _prototypes = default!;
    [Dependency] private PlatoonSpawnRuleSystem _platoons = default!;

    public override void Initialize()
    {
        SubscribeLocalEvent<CMURequisitionsCatalogBuiltEvent>(OnCatalogBuilt);
    }

    private void OnCatalogBuilt(ref CMURequisitionsCatalogBuiltEvent args)
    {
        if (TryComp(args.Computer, out RequisitionsComputerComponent? computer))
            Apply(computer.Categories, GetSettings(computer.Faction));
    }

    public RuMCRequisitionsSettings GetSettings(string faction)
    {
        var platoon = faction switch
        {
            "govfor" => _platoons.SelectedGovforPlatoon,
            "opfor" => _platoons.SelectedOpforPlatoon,
            _ => null,
        };

        var layers = new List<RuMCRequisitionsPrototype>();
        if (platoon != null && _prototypes.TryIndex<RuMCRequisitionsPrototype>(platoon.ID, out var platoonLayer))
            layers.Add(platoonLayer);

        if (_prototypes.TryIndex<RuMCRequisitionsPrototype>(faction, out var factionLayer))
            layers.Add(factionLayer);

        return new RuMCRequisitionsSettings(layers);
    }

    public void Apply(List<RequisitionsCategory> categories, RuMCRequisitionsSettings settings)
    {
        if (settings.Empty)
            return;

        var factionCategory = Loc.GetString("cmu-asrs-category-faction-requisitions");
        foreach (var category in categories)
        {
            if (category.Name == factionCategory)
                category.Entries.RemoveAll(order => settings.IsExcluded(order.Crate));

            foreach (var order in category.Entries)
            {
                if (!settings.TryGetEntry(order.Crate, out var entry))
                    continue;

                order.Cost = entry.Cost ?? order.Cost;
                order.MaxStock = entry.MaxStock ?? order.MaxStock;
                order.StartingStock = entry.StartingStock ?? order.StartingStock;
                order.StockReplenishDelay = entry.StockReplenishDelay ?? order.StockReplenishDelay;
                order.StockReplenishAmount = entry.StockReplenishAmount ?? order.StockReplenishAmount;
                order.RoundLimit = entry.RoundLimit ?? order.RoundLimit;
            }
        }
    }
}
