using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryMedicBelt(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var bag = model.ID.StartsWith("CMU3DMapCarryBag", StringComparison.Ordinal);
        var pouch = model.ID.StartsWith("CMU3DMapCarryBagPouch", StringComparison.Ordinal);
        if (!sprite.Visible || sprite.EnableDirectionOverride ||
            !CMU3DSpriteAppearance.SupportsRotation(model, sprite.NoRotation, sprite.SnapCardinals,
                sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count > 0) ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var basis, false) || !basis.Visible || basis.State.Name != "icon" ||
            !_sprites.LayerMapTryGet((uid, sprite), "openLayer", out var openIndex, false) || openIndex != (pouch ? 2 : 1) ||
            !_sprites.LayerMapTryGet((uid, sprite), "closedLayer", out var closedIndex, false) || closedIndex != (pouch ? 1 : 2) ||
            !_sprites.TryGetLayer((uid, sprite), openIndex, out var open, false) || open.State.Name != (bag ? "open" : "half") ||
            !_sprites.TryGetLayer((uid, sprite), closedIndex, out var closed, false) || closed.State.Name != (bag ? "closed" : "full") ||
            open.Visible && closed.Visible)
            return false;

        foreach (var layer in sprite.AllLayers)
        {
            if (!layer.Visible)
                continue;
            if (layer != basis && layer != open && layer != closed || layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                !Snapshot(actual).IdentityTransform || actual.Color != Color.White || actual.AnimationFrame != 0 ||
                !CMU3DSourceReference.Matches(((ISpriteLayer)actual).ActualRsi?.Path.ToString(), model.ReferenceRsi))
                return false;
        }

        var visible = open.Visible ? open : closed.Visible ? closed : basis;
        return CMU3DSpriteAppearance.TryParts(model, Snapshot(visible), sprite.Offset, sprite.Scale,
            (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DSceneMatch? MedicBelt(CMU3DSceneMatch match, string? path)
    {
        if (!match.Exact)
            return null;
        if (CMU3DSourceReference.Matches(path, match.Model.ReferenceRsi))
            return match;
        if (match.Model.ID.StartsWith("CMU3DMapCarryBag", StringComparison.Ordinal) &&
            _models.TryGetValue(match.Model.ID + "Snow", out var alternate) &&
            CMU3DSourceReference.Matches(path, alternate.ReferenceRsi))
            return match with { Model = alternate };
        if (match.Model.ID is not ("CMU3DMapMedicCarryBag" or "CMU3DMapFieldBeltWebbing" or "CMU3DMapFieldBeltPouch"))
            return null;
        foreach (var id in new[] { match.Model.ID + "Snow", match.Model.ID + "Desert" })
        {
            if (_models.TryGetValue(id, out var model) && CMU3DSourceReference.Matches(path, model.ReferenceRsi))
                return match with { Model = model };
        }
        return null;
    }
}
