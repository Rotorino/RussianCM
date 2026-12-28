using Content.Shared._RMC14.Weapons.Ranged.IFF;
using Content.Shared.CMU14.Round.Roles;
using Robust.Shared.Prototypes;

namespace Content.Server.Station.Systems;

public sealed partial class StationSpawningSystem
{
    private static readonly EntProtoId<IFFFactionComponent> RuMCGovforIff = "GOVFOR";
    private static readonly EntProtoId<IFFFactionComponent> RuMCOpforIff = "OPFOR";

    [Dependency] private GunIFFSystem _rumcIff = default!;

    // Shared loadouts give OPFOR a GOVFOR card.
    private void RuMCMatchIdIffToSide(EntityUid mob, RoundJobSide side)
    {
        if (side is not (RoundJobSide.Govfor or RoundJobSide.Opfor) ||
            !InventorySystem.TryGetSlotEntity(mob, "id", out var id) ||
            !TryComp(id, out ItemIFFComponent? iff))
        {
            return;
        }

        var (own, enemy) = side == RoundJobSide.Govfor
            ? (RuMCGovforIff, RuMCOpforIff)
            : (RuMCOpforIff, RuMCGovforIff);

        if (_rumcIff.HasFaction(id.Value, enemy))
            _rumcIff.SetIdFaction((id.Value, iff), own);
    }
}
