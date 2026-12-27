using Content.Shared._RMC14.DonorGhosts;
using Robust.Shared.GameStates;
using Robust.Shared.Prototypes;

namespace Content.Shared.CMU14.Ghost;

[RegisterComponent, NetworkedComponent, AutoGenerateComponentState(true)]
public sealed partial class CMUAdminGhostSkinComponent : Component
{
    [AutoNetworkedField]
    public ProtoId<RMCDonorGhostPrototype> Skin;
}
