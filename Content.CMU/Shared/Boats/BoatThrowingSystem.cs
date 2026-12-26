using Content.Shared.Throwing;
using Robust.Shared.Physics.Events;

namespace Content.Shared.CMU14.Boats;

/// <summary>
/// Lets thrown items fly over the low hull, so riders' throws don't bounce off their own boat.
/// </summary>
public sealed partial class BoatThrowingSystem : EntitySystem
{
    public override void Initialize()
    {
        SubscribeLocalEvent<BoatComponent, PreventCollideEvent>(OnPreventCollide);
    }

    private void OnPreventCollide(Entity<BoatComponent> ent, ref PreventCollideEvent args)
    {
        if (HasComp<ThrownItemComponent>(args.OtherEntity))
            args.Cancelled = true;
    }
}