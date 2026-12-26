using Content.Shared.Atmos.Rotting;

namespace Content.Server.Atmos.Rotting;

public sealed partial class RottingSystem
{
    public void StartPermanentRot(EntityUid body)
    {
        if (IsRotten(body))
            return;

        if (TryComp<PerishableComponent>(body, out var perishable))
        {
            perishable.RotAccumulator = perishable.RotAfter;
            DirtyField(body, perishable, nameof(PerishableComponent.RotAccumulator));
        }

        var rot = AddComp<RottingComponent>(body);
        rot.NextRotUpdate = _timing.CurTime + rot.RotUpdateRate;
        var ev = new BeginRottingEvent();
        RaiseLocalEvent(body, ref ev);
    }
}
