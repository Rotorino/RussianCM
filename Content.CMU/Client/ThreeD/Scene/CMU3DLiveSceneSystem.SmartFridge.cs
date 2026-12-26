using System.Linq;
using System.Numerics;
using Content.Client.Wires.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TrySmartFridge(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var layers = sprite.AllLayers.ToArray();
        Entity<SpriteComponent?> entity = (sprite.Owner, sprite);
        if (layers.Length != 5 || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            !_sprites.LayerMapTryGet(entity, "powered-base", out var body, false) || body != 1 ||
            !_sprites.LayerMapTryGet(entity, "powered-open", out var open, false) || open != 2 ||
            !_sprites.LayerMapTryGet(entity, "powered-closed", out var door, false) || door != 3 ||
            !_sprites.LayerMapTryGet(entity, WiresVisualLayers.MaintenancePanel, out var panel, false) || panel != 4 ||
            !layers[0].Visible || layers[1].Visible != layers[2].Visible || layers[1].Visible != layers[3].Visible)
            return false;

        for (var i = 0; i < layers.Length; i++)
        {
            if (layers[i] is not SpriteComponent.Layer layer ||
                layer.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                layer.CopyToShaderParameters != null || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                layer.Scale != Vector2.One || layer.Offset != Vector2.Zero || layer.Rotation != Angle.Zero ||
                layer.Texture != null || layer.Color != Color.White || layer.AnimationFrame != 0 ||
                (i == 2 ? layer.ShaderPrototype != "unshaded" : layer.Shader != null || layer.ShaderPrototype != null) ||
                !CMU3DSourceReference.Matches(Snapshot(layer).Rsi, model.ReferenceRsi) ||
                (i, layer.State.Name) is not ((0, "off") or (1, "smartfridge") or (2, "smartfridge_open") or
                    (3, "smartfridge_door") or (4, "panel")))
                return false;
        }

        // The opaque powered door covers the lit interior in all current stock power states.
        var main = (SpriteComponent.Layer) layers[layers[1].Visible ? 1 : 0];
        if (!CMU3DSpriteAppearance.TryParts(model, Snapshot(main), sprite.Offset, sprite.Scale,
                (float) sprite.Rotation.Theta, 1, 1, false, out parts, out key))
            return false;
        if (layers[4].Visible)
        {
            if (!CMU3DSpriteAppearance.TryParts(model, Snapshot((SpriteComponent.Layer) layers[4]),
                    sprite.Offset, sprite.Scale, (float) sprite.Rotation.Theta, 1, 1, false,
                    out var cover, out var suffix))
                return false;
            parts = [..parts, ..cover];
            key += ":" + suffix;
        }
        return parts.Count <= 128;
    }
}
