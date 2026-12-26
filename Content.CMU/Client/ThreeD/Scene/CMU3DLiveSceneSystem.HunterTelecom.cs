using System.Numerics;
using Content.Client.Power;
using Content.Client.Wires.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryHunterTelecom(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var state = model.ReferenceState;
        if (string.IsNullOrEmpty(state))
            return false;

        var server = state == "comm_server";
        if (!sprite.Visible || !sprite.NoRotation || sprite.SnapCardinals != server ||
            !sprite.EnableDirectionOverride || sprite.DirectionOverride != Direction.South ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            sprite.Color != Color.White || sprite.Rotation != Angle.Zero ||
            !_sprites.LayerMapTryGet((uid, sprite), PowerDeviceVisualLayers.Powered, out var power, false) || power != 1 ||
            server && (!_sprites.LayerMapTryGet((uid, sprite), WiresVisualLayers.MaintenancePanel, out var panel, false) || panel != 2))
            return false;

        var index = 0;
        SpriteComponent.Layer? top = null;
        foreach (var candidate in sprite.AllLayers)
        {
            var expected = index switch { 0 => state + "_off", 1 => state, _ => "comm_server_o" };
            if (index >= (server ? 3 : 2) || candidate is not SpriteComponent.Layer layer ||
                layer.State.Name != expected || layer.ActualState?.RsiDirections != RsiDirectionType.Dir1 ||
                !model.SpriteStates.TryGetValue(expected, out var animation) ||
                layer.ActualState.DelayCount != animation.Frames.Count || layer.Color != Color.White ||
                layer.DirOffset != SpriteComponent.DirectionOffset.None || layer.CopyToShaderParameters != null ||
                layer.Scale != Vector2.One || layer.Rotation != Angle.Zero || layer.Offset != Vector2.Zero ||
                layer.Texture != null || !CMU3DSourceReference.Matches(((ISpriteLayer)layer).ActualRsi?.Path.ToString(), model.ReferenceRsi) ||
                (server && index == 1 ? layer.ShaderPrototype != "unshaded" : layer.ShaderPrototype != null || layer.Shader != null))
                return false;
            if (layer.Visible)
                top = layer;
            index++;
        }
        if (top?.ActualState == null || index != (server ? 3 : 2))
            return false;

        // Every frame covers the same opaque pixels. Only the powered server uses the unshaded material.
        var source = Snapshot(top) with { IdentityTransform = true };
        return CMU3DSpriteAppearance.TryParts(model, source, sprite.Offset, sprite.Scale, 0, 1,
            top.ActualState.DelayCount, false, out parts, out key);
    }
}
