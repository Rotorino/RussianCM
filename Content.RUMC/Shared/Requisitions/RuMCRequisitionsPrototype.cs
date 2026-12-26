using Robust.Shared.Prototypes;

namespace Content.Shared._RuMC14.Requisitions;

/// <summary>
///     ASRS settings of the faction or platoon named by this prototype ID. The platoon has priority over the faction.
/// </summary>
[Prototype("rumcRequisitions")]
public sealed partial class RuMCRequisitionsPrototype : IPrototype
{
    [IdDataField]
    public string ID { get; private set; } = default!;

    /// <summary>
    ///     Not sold in the faction requisitions category. Other categories are not affected.
    /// </summary>
    [DataField]
    public HashSet<EntProtoId> Exclude = new();

    /// <summary>
    ///     Crates sold as one unit of their only item, at the unit price.
    /// </summary>
    [DataField]
    public HashSet<EntProtoId> SplitCrates = new();

    /// <summary>
    ///     Settings of single items and whole crates. Override <see cref="Rules"/>.
    /// </summary>
    [DataField]
    public Dictionary<EntProtoId, RuMCRequisitionsEntry> Entries = new();

    /// <summary>
    ///     Shared stock limits of single items. The first matching rule wins.
    /// </summary>
    [DataField]
    public List<RuMCRequisitionsRule> Rules = new();
}

/// <summary>
///     Unset fields keep the generated value.
/// </summary>
[DataDefinition]
public sealed partial class RuMCRequisitionsEntry
{
    /// <summary>
    ///     Replaces the generated price.
    /// </summary>
    [DataField]
    public int? Cost;

    /// <summary>
    ///     Stock of an item is shared by the faction's terminals, stock of a crate is per-terminal. 0 is unlimited.
    /// </summary>
    [DataField]
    public int? MaxStock;

    /// <summary>
    ///     Negative starts at <see cref="MaxStock"/>.
    /// </summary>
    [DataField]
    public int? StartingStock;

    [DataField]
    public TimeSpan? StockReplenishDelay;

    /// <summary>
    ///     Items restock in full if unset.
    /// </summary>
    [DataField]
    public int? StockReplenishAmount;

    /// <summary>
    ///     Per-faction purchases per round, no restock. 0 is unlimited.
    /// </summary>
    [DataField]
    public int? RoundLimit;
}

/// <summary>
///     Matches an item by any of its fields. The stock size is the largest single bundle with the item.
/// </summary>
[DataDefinition]
public sealed partial class RuMCRequisitionsRule
{
    [DataField(required: true)]
    public TimeSpan Delay;

    [DataField]
    public HashSet<EntProtoId> Items = new();

    /// <summary>
    ///     Catalog category names.
    /// </summary>
    [DataField]
    public HashSet<string> Categories = new();

    /// <summary>
    ///     Item ID beginnings.
    /// </summary>
    [DataField]
    public List<string> Prefixes = new();

    /// <summary>
    ///     Item ID parts.
    /// </summary>
    [DataField]
    public List<string> Contains = new();

    public bool Matches(string category, EntProtoId item)
    {
        if (Items.Contains(item) || Categories.Contains(category))
            return true;

        foreach (var prefix in Prefixes)
        {
            if (item.Id.StartsWith(prefix, StringComparison.Ordinal))
                return true;
        }

        foreach (var part in Contains)
        {
            if (item.Id.Contains(part, StringComparison.Ordinal))
                return true;
        }

        return false;
    }
}
