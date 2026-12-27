using Content.Server.GameTicking;
using Content.Shared._RMC14.Intel;
using Content.Shared._RMC14.Vehicle.Supply;
using Content.Shared.CMU14.Vehicle.Supply;

namespace Content.Server._RMC14.Vehicle;

public sealed partial class VehicleSupplySystem
{
    [Dependency] private GameTicker _vehicleTicker = default!;
    // RuMC edit: setgamepreset can change SelectedPreset during an ongoing round.
    private bool Insurgency => (_vehicleTicker.CurrentPreset ?? _round.SelectedPreset ?? _vehicleTicker.Preset)?.ID == "Insurgency";

    private void OnIntelTreeCreated(ref CMUIntelTreeCreatedEvent ev)
    {
        if (!string.Equals(ev.Team, Team.GovFor, StringComparison.OrdinalIgnoreCase)) // RuMC edit: include short trees.
            return;

        ConfigureGovforCallIns(ev.Tree);
    }

    private bool ModeAllowsVehicle(string? side, VehicleSupplyEntry entry)
    {
        if (Insurgency && entry.Group is "vehicle-fighter" or "vehicle-vtol")
            return false;
        if (side == Team.GovFor)
            return GovforVehicleAvailable(entry.Group);

        return !Insurgency || entry.Group != "vehicle-tank";
    }
}
