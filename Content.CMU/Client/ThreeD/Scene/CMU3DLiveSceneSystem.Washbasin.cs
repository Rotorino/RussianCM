using System.Numerics;
using Content.Shared.Chemistry;
using Content.Shared.Chemistry.Components;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryWashbasin(CMU3DSceneCatalog catalog, EntityUid uid, SpriteComponent sprite,
        CMU3DModelPrototype model, out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.EnableDirectionOverride || sprite.NoRotation || sprite.SnapCardinals ||
            sprite.Scale != Vector2.One || sprite.Offset != Vector2.Zero || sprite.Rotation != Angle.Zero ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !HasComp<SolutionContainerVisualsComponent>(uid) ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var bowl, false) || !bowl.Visible ||
            bowl.State.Name != model.ReferenceState || bowl.Color != Color.White ||
            !_sprites.LayerMapTryGet((uid, sprite), SolutionContainerLayers.Fill, out var index, false) || index != 1 ||
            !_sprites.TryGetLayer((uid, sprite), index, out var fill, false))
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (!layer.Visible)
                continue;
            if (layer != bowl && layer != fill || layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { RsiDirections: RsiDirectionType.Dir4, DelayCount: 1 } ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                !Snapshot(actual).IdentityTransform || actual.AnimationFrame != 0 ||
                !CMU3DSourceReference.Matches(((ISpriteLayer)actual).ActualRsi?.Path.ToString(), model.ReferenceRsi))
                return false;
        }

        // The supply tank and the drain buffer are independent. Only the mapped
        // fill layer is visible in the bowl when a player pours in liquid.
        if (!fill.Visible)
        {
            parts = model.Parts;
            key = "dry";
            return true;
        }
        if (fill.State.Name != "sink-fill-1" || !CMU3DReagentTankAppearance.ValidColor(fill.Color) ||
            catalog.WashbasinFill() is not { } surface)
            return false;
        List<CMU3DModelPart> result = [..model.Parts];
        foreach (var part in surface.Parts)
            result.Add(new CMU3DModelPart
            {
                Label = part.Label,
                Min = part.Min,
                Max = part.Max,
                Color = part.Color * fill.Color,
            });
        parts = result;
        key = "drain:" + fill.Color.ToHex();
        return true;
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? WashbasinFill() =>
        _models.TryGetValue("CMU3DMapWashbasinFill", out var fill) ? fill : null;
}
