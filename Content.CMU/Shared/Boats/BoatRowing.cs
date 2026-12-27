using Content.Shared.Buckle.Components;
using Content.Shared.CMU14.Vehicle.Open;
using Robust.Shared.GameStates;
using Robust.Shared.Serialization;

namespace Content.Shared.CMU14.Boats;

/// <summary>
/// A seat that puts the oars out while someone is in it.
/// </summary>
[RegisterComponent, NetworkedComponent]
public sealed partial class BoatSeatComponent : Component;

[Serializable, NetSerializable]
public enum BoatVisuals : byte
{
    Rowing,
}

public sealed partial class BoatRowingSystem : EntitySystem
{
    [Dependency] private SharedAppearanceSystem _appearance = default!;

    public override void Initialize()
    {
        SubscribeLocalEvent<BoatSeatComponent, StrappedEvent>(OnStrapped);
        SubscribeLocalEvent<BoatSeatComponent, UnstrappedEvent>(OnUnstrapped);
    }

    private void OnStrapped(Entity<BoatSeatComponent> ent, ref StrappedEvent args)
    {
        SetRowing(ent, true);
    }

    private void OnUnstrapped(Entity<BoatSeatComponent> ent, ref UnstrappedEvent args)
    {
        SetRowing(ent, false);
    }

    private void SetRowing(EntityUid seat, bool rowing)
    {
        // Only the driver's seat rows.
        if (TryComp(seat, out CMUVehicleSeatComponent? comp) && comp.Driver && comp.Vehicle is { } boat)
            _appearance.SetData(boat, BoatVisuals.Rowing, rowing);
    }
}
