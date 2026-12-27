using System.Numerics;
using Content.Client.Wires.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private static readonly string[] HunterHealthComputerLayers =
        ["computerLayerBody", "computerLayerKeyboard", "computerLayerScreen", "computerLayerKeys"];

    private bool TryHunterHealthMonitor(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var table = model.ID is "CMU3DHunterCrewTableLeft" or "CMU3DHunterCrewTableRight";
        var hull = model.ID.StartsWith("CMU3DHunterCrewHull", StringComparison.Ordinal);
        var fixedFacing = table || hull;
        var state = model.ReferenceState;
        var frames = state == "smallmonitor" ? 1 : 9;
        if (!sprite.Visible || sprite.NoRotation != fixedFacing || sprite.SnapCardinals || sprite.EnableDirectionOverride != fixedFacing ||
            fixedFacing && (sprite.DirectionOverride != (table ? Direction.North : Direction.South) ||
                            model.ReferenceDirection != (table ? 1 : 0)) ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 || sprite.Color != Color.White ||
            sprite.Offset != model.SourceSpriteOffset || sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero)
            return false;

        if (!_sprites.LayerMapTryGet((uid,sprite), WiresVisualLayers.MaintenancePanel, out var panel, false) || panel != 4)
            return false;
        var index = 0;
        SpriteComponent.Layer? uppermost = null;
        foreach (var layer in sprite.AllLayers)
        {
            if (index > panel || layer is not SpriteComponent.Layer actual ||
                index < panel && (!_sprites.LayerMapTryGet((uid,sprite), HunterHealthComputerLayers[index], out var slot, false) || slot != index) ||
                actual.State.Name != state || actual.ActualState?.RsiDirections != RsiDirectionType.Dir4 ||
                actual.ActualState.DelayCount != frames || actual.Color != Color.White || actual.Texture != null ||
                actual.CopyToShaderParameters != null || actual.DirOffset != SpriteComponent.DirectionOffset.None ||
                actual.Scale != Vector2.One || actual.Rotation != Angle.Zero || actual.Offset != Vector2.Zero ||
                !CMU3DSourceReference.Matches(((ISpriteLayer)actual).ActualRsi?.Path.ToString(), model.ReferenceRsi) ||
                (index is 2 or 3 ? actual.ShaderPrototype != "unshaded" : actual.ShaderPrototype != null || actual.Shader != null))
                return false;
            if (actual.Visible)
                uppermost = actual;
            index++;
        }
        if (index != panel+1 || uppermost == null)
            return false;
        if (uppermost.ShaderPrototype != "unshaded")
        {
            if (!fixedFacing || !_prototypes.TryIndex<CMU3DModelPrototype>(model.ID + "Shaded", out var shaded))
                return false;
            model = shaded;
        }

        // Every painted pixel in every crew frame is opaque and the footprint is constant per direction.
        var source = Snapshot(uppermost) with { IdentityTransform = true };
        if (!CMU3DSpriteAppearance.TryParts(model, source, sprite.Offset, sprite.Scale, 0, 4, frames, false,
                out parts, out key))
            return false;
        if (fixedFacing)
            key = model.ID + ":" + key;
        return true;
    }
}
