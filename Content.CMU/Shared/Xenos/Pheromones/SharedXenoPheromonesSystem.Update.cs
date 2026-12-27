using Content.Shared.FixedPoint;

namespace Content.Shared._RMC14.Xenonids.Pheromones;

public abstract partial class SharedXenoPheromonesSystem
{
    // Rebuilt each update, so removed receivers and changing emitters cannot leave stale strengths.
    private readonly Dictionary<EntityUid, FixedPoint2> _cmuPreviousFrenzy = new();

    // A sessionless xeno has no menu. Use the same choice handler for cost, upkeep and effects.
    public bool TryStartFrenzy(EntityUid uid) => TryStartPheromones(uid, XenoPheromones.Frenzy);

    public XenoPheromones? ActiveMode(EntityUid uid)
        => TryComp<XenoActivePheromonesComponent>(uid, out var active) ? active.Pheromones : null;

    public bool TryStartPheromones(EntityUid uid, XenoPheromones mode)
    {
        if (_net.IsClient || HasComp<XenoActivePheromonesComponent>(uid) ||
            !TryComp<XenoPheromonesComponent>(uid, out var pheromones))
            return false;

        foreach (var _ in _rmcActions.GetActionsWithEvent<XenoPheromonesActionEvent>(uid))
        {
            var choice = new XenoPheromonesChosenBuiMsg(mode);
            OnXenoPheromonesChosenBui((uid, pheromones), ref choice);
            return HasComp<XenoActivePheromonesComponent>(uid);
        }

        return false;
    }
}
