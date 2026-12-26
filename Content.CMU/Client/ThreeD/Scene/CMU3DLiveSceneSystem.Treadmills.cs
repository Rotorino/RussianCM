using System.Numerics;
using Content.Shared.CMU14.Gym;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    // The combined east-facing mesh includes the belt and the overlay from OnTreadmillMapInit.
    private void CollectTreadmillParts(EntityUid console, HashSet<EntityUid> covered)
    {
        if (!TryComp<CMUTreadmillComponent>(console, out var machine))
            return;

        var front = Transform(console);
        if (machine.Other is { } back && TryComp<CMUTreadmillComponent>(back, out var belt) &&
            belt.Other == console && belt.Running == machine.Running &&
            TryComp(back, out TransformComponent? rear) && rear.ParentUid == front.ParentUid &&
            Vector2.DistanceSquared(rear.LocalPosition, front.LocalPosition - Vector2.UnitX) < 1e-8f &&
            rear.LocalRotation == front.LocalRotation &&
            IsTreadmillPart(back, "CMUTreadmillBack", machine.Running ? "back_on" : "back_off"))
            covered.Add(back);

        var children = front.ChildEnumerator;
        while (children.MoveNext(out var child))
        {
            if (Transform(child).LocalPosition == Vector2.Zero &&
                IsTreadmillPart(child, "CMUTreadmillHandles", "treadmill_overlay"))
                covered.Add(child);
        }
    }

    private bool IsTreadmillPart(EntityUid uid, string prototype, string state)
    {
        if (!TryComp(uid, out MetaDataComponent? meta) || meta.EntityPrototype?.ID != prototype ||
            !TryComp<SpriteComponent>(uid, out var sprite) || sprite.Offset != Vector2.Zero ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero || sprite.Color != Color.White ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0)
            return false;

        var found = false;
        foreach (var layer in sprite.AllLayers)
        {
            if (!layer.Visible || layer.Color.A <= 0 || !layer.RsiState.IsValid && layer.Texture == null)
                continue;
            if (found || layer is not SpriteComponent.Layer actual)
                return false;
            var source = Snapshot(actual);
            if (!source.IdentityTransform || source.State != state || source.Color != Color.White ||
                !CMU3DSourceReference.Matches(source.Rsi, "CMU14/Structures/Gym/treadmill.rsi"))
                return false;
            found = true;
        }

        return found;
    }
}
