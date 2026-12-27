using Robust.Shared.GameStates;

namespace Content.Shared._RuMC14.Insurgency;

/// <summary>Access to the cell tablet follows command, even when the device changes hands.</summary>
[RegisterComponent, NetworkedComponent]
public sealed partial class RuMCCellCommanderComponent : Component;
