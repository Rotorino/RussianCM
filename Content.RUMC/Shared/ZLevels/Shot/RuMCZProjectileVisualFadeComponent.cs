using System.Numerics;
using Robust.Shared.GameStates;

namespace Content.Shared._RuMC14.ZLevels.Shot;

/// <summary>
/// Fades a cross-level bullet's sprite offset to zero by the target.
/// </summary>
[RegisterComponent, NetworkedComponent, AutoGenerateComponentState]
[Access(typeof(RuMCZShotSystem))]
public sealed partial class RuMCZProjectileVisualFadeComponent : Component
{
    /// <summary>
    /// Where the bullet was spawned, in map coordinates.
    /// </summary>
    [DataField, AutoNetworkedField]
    public Vector2 Start;

    /// <summary>
    /// Distance from the spawn point to the aimed point.
    /// </summary>
    [DataField, AutoNetworkedField]
    public float Length;
}
