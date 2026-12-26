using Robust.Shared.GameStates;

namespace Content.Shared.CMU14.Boats;

/// <summary>
/// A grid vehicle that is only fast on deep water.
/// </summary>
[RegisterComponent, NetworkedComponent]
public sealed partial class BoatComponent : Component
{
    [DataField]
    public float ShallowSpeedMultiplier = 0.15f;
}
