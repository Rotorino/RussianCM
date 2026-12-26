namespace Content.Server.CMU14.Xenomorphs.Lurker;

[RegisterComponent]
public sealed partial class CMULurkerCombatComponent : Component
{
    [DataField] public bool Vampire;
    public TimeSpan HeadbiteUntil;
}
