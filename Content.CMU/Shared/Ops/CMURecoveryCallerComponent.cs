namespace Content.Shared.CMU14.Ops;

[RegisterComponent]
public sealed partial class CMURecoveryCallerComponent : Component
{
    [DataField(required: true)]
    public string Faction = default!;
}
