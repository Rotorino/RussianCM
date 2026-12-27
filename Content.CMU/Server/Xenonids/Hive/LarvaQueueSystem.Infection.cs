using Content.Shared._RMC14.Xenonids;
using Content.Shared._RMC14.Xenonids.Parasite;

namespace Content.Server._RMC14.Xenonids.JoinXeno;

public sealed partial class LarvaQueueSystem
{
    // Reservation and transfer must agree, including during initialization of a new larva.
    internal bool CMUCanClaimInfection(EntityUid attached, VictimInfectedComponent infected)
    {
        return _ghostQuery.HasComp(attached) ||
               (attached == infected.CMUInfectorDrone &&
                TryComp(attached, out XenoComponent? xeno) && xeno.Role == LesserDroneRole);
    }
}
