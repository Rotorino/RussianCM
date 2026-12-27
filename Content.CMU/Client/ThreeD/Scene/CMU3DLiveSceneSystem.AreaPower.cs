using System.Numerics;
using Content.Client.Wires.Visualizers;
using Content.Shared._RMC14.Power;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private static readonly Enum[] ApcLayerKeys = [WiresVisualLayers.MaintenancePanel, RMCApcSpriteLayers.ChargeState,
        RMCApcSpriteLayers.InterfaceLock, RMCApcSpriteLayers.PanelLock, RMCApcSpriteLayers.Equipment,
        RMCApcSpriteLayers.Lighting, RMCApcSpriteLayers.Environment];

    internal bool TryAreaPowerParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model, float yaw,
        out IReadOnlyList<CMU3DModelPart> parts, out string key, out Vector2 translation)
    {
        parts = [];
        key = string.Empty;
        translation = Vector2.Zero;
        if (!HasComp<RMCApcComponent>(uid) || !sprite.Visible || sprite.NoRotation || sprite.SnapCardinals ||
            sprite.EnableDirectionOverride || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero || sprite.Color != Color.White ||
            !float.IsFinite(sprite.Offset.X) || !float.IsFinite(sprite.Offset.Y) ||
            !_sprites.LayerMapTryGet((uid, sprite), "base", out var index, false) || index != 0)
            return false;
        SpriteComponent.Layer? selected = null;
        var working = false;
        var count = 0;
        foreach (var item in sprite.AllLayers)
        {
            var i = count++;
            if (i > ApcLayerKeys.Length)
            {
                if (item.Visible)
                    return false;
                continue;
            }
            if (item is not SpriteComponent.Layer layer || layer.ActualState?.RsiDirections != RsiDirectionType.Dir4 ||
                !CMU3DSourceReference.Matches(((ISpriteLayer) layer).ActualRsi?.Path.ToString(), model.ReferenceRsi) ||
                layer.Color != Color.White || layer.Texture != null || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                layer.Scale != Vector2.One || layer.Offset != Vector2.Zero || layer.Rotation != Angle.Zero ||
                layer.CopyToShaderParameters != null ||
                (i >= 2 ? layer.ShaderPrototype != "unshaded" : layer.Shader != null || layer.ShaderPrototype != null))
                return false;
            if (i > 0 && (!_sprites.LayerMapTryGet((uid, sprite), ApcLayerKeys[i-1], out index, false) || index != i))
                return false;
            var state = layer.State.Name;
            if (i == 0)
            {
                if (!layer.Visible || state is not ("base" or "apcewires" or "apc1" or "apc2"))
                    return false;
                working = state == "base";
                selected = layer;
                continue;
            }
            if (i == 1)
            {
                if (state != "panel" || layer.Visible)
                    return false;
                continue;
            }
            if (layer.Visible != working)
                return false;
            if (!working)
                continue;
            var supported = i switch
            {
                2 => state is "display-charging" or "display-lack" or "display-full",
                3 => state is "apcox-0" or "apcox-1",
                4 => state == "apcox-1",
                5 => state == "apco0-2",
                6 => state == "apco1-2",
                7 => state == "apco2-2",
                _ => false
            };
            if (!supported)
                return false;
            if (i == 2)
                selected = layer;
        }
        if (count < 8 || selected?.ActualState == null)
            return false;
        var source = Snapshot(selected) with { IdentityTransform = true };
        if (!CMU3DSpriteAppearance.TryParts(model, source, Vector2.Zero, sprite.Scale, 0, 4,
                selected.ActualState.DelayCount, false, out parts, out key))
            return false;
        translation = CMU3DSpriteAppearance.RotateOffset(sprite.Offset, yaw);
        return true;
    }
}
