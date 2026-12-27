using Robust.Shared.GameStates;

namespace Content.Shared._RuMC14.ZLevels.LookDepth;

/// <summary>
/// How many levels up the viewer looks while looking up.
/// </summary>
[RegisterComponent, NetworkedComponent, AutoGenerateComponentState]
[Access(typeof(RuMCZLevelLookDepthSystem))]
public sealed partial class RuMCZLevelLookDepthComponent : Component
{
    [DataField, AutoNetworkedField]
    public int Depth = 1;
}
