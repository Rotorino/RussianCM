using Content.Shared.EntityTable;
using Robust.Shared.Prototypes;

namespace Content.Shared.CMU14.Fishing.Components;

/// <summary>
/// An explosive that kills fish when it goes off in water.
/// </summary>
[RegisterComponent]
public sealed partial class BlastFishingComponent : Component
{
    [DataField]
    public ProtoId<EntityTablePrototype> FishTable = "WaterFishTable";

    [DataField]
    public int MinFish = 0;

    [DataField]
    public int MaxFish = 4;

    [DataField]
    public float Spread = 2f;

    [DataField]
    public TimeSpan Delay = TimeSpan.FromSeconds(1);
}
