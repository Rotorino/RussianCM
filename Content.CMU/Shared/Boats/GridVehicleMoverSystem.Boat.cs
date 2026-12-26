using Content.Shared.CMU14.Boats;

namespace Content.Shared.Vehicle;

public sealed partial class GridVehicleMoverSystem
{
    private readonly HashSet<Entity<BoatWaterComponent>> _boatWater = new();

    // Looked up by area: some maps save their deep water unanchored.
    private bool IsOverBoatWater(EntityUid uid)
    {
        _boatWater.Clear();
        lookup.GetEntitiesInRange(Transform(uid).Coordinates, 0.5f, _boatWater);
        foreach (var water in _boatWater)
        {
            // Water under a grate or platform counts as ground.
            if (_rmcWater.IsActiveWater(water.Owner, uid))
                return true;
        }

        return false;
    }

    private float BoatSpeedMultiplier(EntityUid uid)
    {
        if (!TryComp(uid, out BoatComponent? boat))
            return 1f;

        return IsOverBoatWater(uid)
            ? 1f
            : boat.ShallowSpeedMultiplier;
    }
}
