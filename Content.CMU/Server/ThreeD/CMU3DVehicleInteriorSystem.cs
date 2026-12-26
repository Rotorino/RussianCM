using Content.Shared._RMC14.Vehicle;
using Content.Shared.CMU14.ThreeD;

namespace Content.Server.CMU14.ThreeD;

/// <summary>Identify private cabin maps for fixture placement in the first-person renderer.</summary>
public sealed partial class CMU3DVehicleInteriorSystem : EntitySystem
{
    public override void Initialize()
    {
        SubscribeLocalEvent<VehicleInteriorComponent, VehicleInteriorLoadedEvent>(OnLoaded);
    }

    private void OnLoaded(Entity<VehicleInteriorComponent> ent, ref VehicleInteriorLoadedEvent args)
    {
        EnsureComp<CMU3DVehicleCabinComponent>(args.MapUid);
    }
}
