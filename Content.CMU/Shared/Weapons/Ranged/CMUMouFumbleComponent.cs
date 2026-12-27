using Robust.Shared.GameStates;
using Robust.Shared.Serialization.TypeSerializers.Implementations.Custom;

namespace Content.Shared.CMU14.Weapons.Ranged;

[RegisterComponent, NetworkedComponent, AutoGenerateComponentState, AutoGenerateComponentPause]
public sealed partial class CMUMouFumbleComponent : Component
{
    [DataField, AutoNetworkedField]
    public EntityUid? LastShooter;

    [DataField(customTypeSerializer: typeof(TimeOffsetSerializer)), AutoNetworkedField, AutoPausedField]
    public TimeSpan LastShot;

    [DataField, AutoNetworkedField]
    public bool Reloaded;

    [DataField, AutoNetworkedField]
    public int RushedCycles;
}
