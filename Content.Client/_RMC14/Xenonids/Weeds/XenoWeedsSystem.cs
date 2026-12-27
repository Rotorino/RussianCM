using Content.Shared._RMC14.Xenonids.Weeds;
using Content.Shared.Doors.Components;
using Content.Shared.Tag;
using Robust.Shared.Physics.Components;
using Robust.Shared.Prototypes;

namespace Content.Client._RMC14.Xenonids.Weeds;

// CMU14: client-side prediction for solid wall / closed airlock weed blockers.
public sealed partial class XenoWeedsSystem : SharedXenoWeedsSystem
{
    [Dependency] private TagSystem _tag = default!;

    private static readonly ProtoId<TagPrototype> IgnoredTag = "SpreaderIgnore";
    private static readonly ProtoId<TagPrototype> WallTag = "Wall";

    private EntityQuery<AirlockComponent> _airlockQuery;
    private EntityQuery<AllowWeedSpreadComponent> _allowWeedSpreadQuery;
    private EntityQuery<DoorComponent> _doorQuery;
    private EntityQuery<PhysicsComponent> _physicsQuery;

    public override void Initialize()
    {
        base.Initialize();

        _airlockQuery = GetEntityQuery<AirlockComponent>();
        _allowWeedSpreadQuery = GetEntityQuery<AllowWeedSpreadComponent>();
        _doorQuery = GetEntityQuery<DoorComponent>();
        _physicsQuery = GetEntityQuery<PhysicsComponent>();
    }

    protected override bool IsTileStructureBlockingWeeds(EntityUid uid)
    {
        if (_tag.HasTag(uid, IgnoredTag) || _allowWeedSpreadQuery.HasComp(uid))
            return false;

        if (_tag.HasTag(uid, WallTag))
            return true;

        return _airlockQuery.HasComp(uid) &&
               _doorQuery.TryComp(uid, out var door) &&
               door.ChangeAirtight &&
               _physicsQuery.TryComp(uid, out var physics) &&
               physics.CanCollide;
    }
}
