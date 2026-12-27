using System.Diagnostics.CodeAnalysis;
using Content.Shared._RuMC14.Requisitions;
using Robust.Shared.Prototypes;

namespace Content.Server._RuMC14.Requisitions;

/// <summary>
///     ASRS settings of one terminal, highest priority first.
/// </summary>
public sealed class RuMCRequisitionsSettings(IReadOnlyList<RuMCRequisitionsPrototype> layers)
{
    public bool Empty => layers.Count == 0;

    public bool IsExcluded(EntProtoId id)
    {
        foreach (var layer in layers)
        {
            if (layer.Exclude.Contains(id))
                return true;
        }

        return false;
    }

    public bool IsSplit(EntProtoId crate)
    {
        foreach (var layer in layers)
        {
            if (layer.SplitCrates.Contains(crate))
                return true;
        }

        return false;
    }

    public bool TryGetEntry(EntProtoId id, [NotNullWhen(true)] out RuMCRequisitionsEntry? entry)
    {
        foreach (var layer in layers)
        {
            if (layer.Entries.TryGetValue(id, out entry))
                return true;
        }

        entry = null;
        return false;
    }

    /// <summary>
    ///     Null if no rule limits the item.
    /// </summary>
    public TimeSpan? GetRuleDelay(string category, EntProtoId item)
    {
        foreach (var layer in layers)
        foreach (var rule in layer.Rules)
        {
            if (rule.Matches(category, item))
                return rule.Delay;
        }

        return null;
    }
}
