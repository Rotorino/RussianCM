using Robust.Shared.GameStates;
using Robust.Shared.Prototypes;

namespace Content.Shared._RuMC14.Armor;

[RegisterComponent, NetworkedComponent]
public sealed partial class RuMCArmorRestrictionComponent : Component
{
    [DataField]
    public HashSet<EntProtoId> AllowedEquipment = new();
}
