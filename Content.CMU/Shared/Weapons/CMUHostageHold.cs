using Content.Shared.Movement.Systems;
using Robust.Shared.GameStates;

namespace Content.Shared.CMU14.Weapons;

[RegisterComponent, NetworkedComponent]
public sealed partial class CMUHostageHoldComponent : Component;

public sealed partial class CMUHostageMovementSystem : EntitySystem
{
    [Dependency] private MovementSpeedModifierSystem _movement = default!;

    public override void Initialize()
    {
        SubscribeLocalEvent<CMUHostageHoldComponent, ComponentStartup>(Refresh);
        SubscribeLocalEvent<CMUHostageHoldComponent, ComponentShutdown>(Refresh);
        SubscribeLocalEvent<CMUHostageHoldComponent, RefreshMovementSpeedModifiersEvent>(OnSpeed);
    }

    private void Refresh<T>(Entity<CMUHostageHoldComponent> ent, ref T args)
    {
        if (!TerminatingOrDeleted(ent))
            _movement.RefreshMovementSpeedModifiers(ent.Owner);
    }

    private void OnSpeed(Entity<CMUHostageHoldComponent> ent, ref RefreshMovementSpeedModifiersEvent args)
    {
        if (ent.Comp.Running)
            args.CapSpeed(1.5f);
    }
}
