using System.Linq;
using Content.Server._RuMC14.Requisitions; // RuMC edit
using Content.Shared._RMC14.Requisitions;
using Content.Shared._RMC14.Requisitions.Components;
using Robust.Shared.Prototypes;

namespace Content.Server._RMC14.Requisitions;

/// <summary>Stock belongs to the faction account, so replacing a console cannot refill it.</summary>
[RegisterComponent]
public sealed partial class CMUGovforStockComponent : Component
{
    internal readonly Dictionary<EntProtoId, RequisitionsSystem.ItemizedSource> Stock = new();
}

public sealed partial class RequisitionsSystem
{
    [Dependency] private RuMCRequisitionsSettingsSystem _requisitionsSettings = default!; // RuMC edit

    // The regular crates contain two or four kits. Sell one intact kit at the existing unit price.
    // RuMC edit: settings moved to rumcRequisitions
    private void SplitGovforLauncherCrates(RequisitionsComputerComponent computer)
    {
        var settings = _requisitionsSettings.GetSettings(computer.Faction); // RuMC edit
        foreach (var entry in computer.Categories.SelectMany(category => category.Entries))
        {
            if (!settings.IsSplit(entry.Crate) || // RuMC edit
                !TryGetDeterministicManifest(entry, out var manifest) || manifest.Count != 1)
                continue;

            var (item, amount) = manifest.Single();
            entry.Crate = item;
            entry.CMUFactionVendorItem = true;
            entry.Cost = Math.Max(1, (int) Math.Round((double) entry.Cost / amount, MidpointRounding.AwayFromZero));
            entry.Name = _prototypeManager.Index(item).Name;
        }
    }

    // A mixed crate, a vendor row and a specialist row can all offer the same item.
    // Keep the order manifests for delivery and pricing, but count only the largest single bundle.
    private void BindGovforStock(Entity<RequisitionsComputerComponent> computer, ItemizedCatalogRuntime runtime)
    {
        // RuMC edit start
        var settings = _requisitionsSettings.GetSettings(computer.Comp.Faction);
        if (settings.Empty || computer.Comp.Account is not { } account)
            // RuMC edit end
            return;

        var stock = EnsureComp<CMUGovforStockComponent>(account).Stock;
        foreach (var (item, keys) in runtime.SourcesByItem)
        {
            // RuMC edit start
            settings.TryGetEntry(item, out var tuned);
            if (tuned?.MaxStock <= 0)
            {
                stock.Remove(item);
                continue;
            }

            var ruleDelay = keys.Max(key => settings.GetRuleDelay(computer.Comp.Categories[key.Category].Name, item));
            if (ruleDelay == null && tuned?.MaxStock == null)
                continue;

            var delay = tuned?.StockReplenishDelay ?? ruleDelay ??
                keys.Max(key => runtime.Sources[key].Entry.StockReplenishDelay);
            var amount = tuned?.MaxStock ?? keys.Max(key => runtime.Sources[key].Manifest[item]);
            if (!stock.TryGetValue(item, out var pool))
            {
                var entry = new RequisitionsEntry
                {
                    Crate = item,
                    MaxStock = amount,
                    StartingStock = tuned?.StartingStock ?? -1,
                    StockReplenishDelay = delay,
                    StockReplenishAmount = tuned?.StockReplenishAmount ?? amount,
                };
                pool = new ItemizedSource(entry, new() { [item] = 1 }, _timing.CurTime);
                stock.Add(item, pool);
            }
            else if (tuned != null)
            {
                // The pool can be older than the platoon selection
                if (tuned.MaxStock != null)
                {
                    pool.Current[item] = Math.Clamp(pool.Current[item] + amount - pool.Maximum[item], 0, amount);
                    pool.Maximum[item] = amount;
                }

                pool.Entry.StockReplenishDelay = delay;
                pool.Entry.StockReplenishAmount = tuned.StockReplenishAmount ?? pool.Maximum[item];
            }
            // RuMC edit end

            foreach (var key in keys)
            {
                var source = runtime.Sources[key];
                var entry = source.Entry;
                if (source.SharedStock == null || delay > entry.StockReplenishDelay)
                    entry.StockReplenishDelay = delay;
                entry.StartingStock = entry.MaxStock = entry.StockReplenishAmount = 1;
                source.SharedStock = stock;
            }

            // The itemized browser and checkout need exactly one reference to this pool.
            runtime.LimitedSources.Add(pool);
            keys.RemoveRange(1, keys.Count - 1);
        }
    }

    private static RequisitionsStockInfo GetGovforBundleStock(
        ItemizedSource source, (int Category, int Order) key, TimeSpan time)
    {
        var current = 1;
        var seconds = 0;
        foreach (var (item, required) in source.Manifest)
        {
            var stock = source.StockFor(item);
            if (stock.Unlimited || stock.Current[item] >= required)
                continue;

            current = 0;
            seconds = Math.Max(seconds, SecondsUntilReplenish(stock, time));
        }

        return new RequisitionsStockInfo(key.Category, key.Order, current, 1, seconds);
    }
}
