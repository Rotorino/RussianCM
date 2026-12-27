using Robust.Shared.GameStates;

namespace Content.Shared.CMU14.ThreeD;

/// <summary>Legacy map marker retained for saved maps. First-person eligibility follows the controlled actor.</summary>
[RegisterComponent, NetworkedComponent]
public sealed partial class CMU3DMapComponent : Component;
