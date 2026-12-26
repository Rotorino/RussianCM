using Robust.Shared.GameStates;

namespace Content.Shared.CMU14.Boats;

/// <summary>
/// Water deep enough for a boat.
/// </summary>
[RegisterComponent, NetworkedComponent]
public sealed partial class BoatWaterComponent : Component;
