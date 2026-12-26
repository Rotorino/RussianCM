namespace Content.Server.CMU14.ThreeD;

/// <summary>Legacy component retained for vehicles serialized with the original map opt-in.</summary>
[RegisterComponent]
public sealed partial class CMU3DVehicleInteriorComponent : Component
{
    public EntityUid Map;
}
