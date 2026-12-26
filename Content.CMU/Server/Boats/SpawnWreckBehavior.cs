using Content.Server.Destructible;
using Content.Server.Destructible.Thresholds.Behaviors;
using Robust.Server.GameObjects;
using Robust.Shared.Prototypes;

namespace Content.Server.CMU14.Boats;

/// <summary>
/// Leaves wreckage where the destroyed entity was, facing the same way. On water, the wreckage sinks.
/// </summary>
[Serializable]
[DataDefinition]
public sealed partial class SpawnWreckBehavior : IThresholdBehavior
{
    /// <summary>
    /// The wreckage to spawn.
    /// </summary>
    [DataField(required: true)]
    public EntProtoId Wreck;

       public void Execute(EntityUid owner, DestructibleSystem system, EntityUid? cause = null)
    {
        var transform = system.EntityManager.System<TransformSystem>();
        var wreck = system.EntityManager.SpawnEntity(Wreck, transform.GetMapCoordinates(owner));
        transform.SetWorldRotation(wreck, transform.GetWorldRotation(owner));
    }
}