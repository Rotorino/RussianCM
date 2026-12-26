using System.Linq;
using System.Numerics;
using Content.Client.Kitchen.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryMicrowave(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        Entity<SpriteComponent?> entity = (sprite.Owner, sprite);
        var layers = sprite.AllLayers.ToArray();
        if (sprite.Color != Color.White || sprite.EnableDirectionOverride || layers.Length != 4 ||
            !_sprites.LayerMapTryGet(entity, MicrowaveVisualizerLayers.Base, out var body, false) || body != 0 ||
            !_sprites.LayerMapTryGet(entity, MicrowaveVisualizerLayers.BaseUnlit, out var lamp, false) || lamp != 1 ||
            !_sprites.LayerMapTryGet(entity, "bloody", out var stain, false) || stain != 2 ||
            !_sprites.LayerMapTryGet(entity, "bloodyunshaded", out var glow, false) || glow != 3 ||
            !layers[0].Visible)
            return false;

        var composed = new List<CMU3DModelPart>();
        for (var i = 0; i < layers.Length; i++)
        {
            if (!layers[i].Visible)
                continue;
            if (layers[i] is not SpriteComponent.Layer layer ||
                layer.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                layer.CopyToShaderParameters != null || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                layer.Scale != Vector2.One || layer.Offset != Vector2.Zero || layer.Rotation != Angle.Zero ||
                layer.Texture != null || (i is 1 or 3 ? layer.ShaderPrototype != "unshaded" :
                    layer.Shader != null || layer.ShaderPrototype != null) ||
                (i, layer.State.Name) is not ((0, "mw0" or "mw" or "mwb") or
                    (1, "mw_unlit" or "mw_running_unlit") or (2, "mwbloody0") or (3, "mwbloody1")) ||
                !CMU3DSpriteAppearance.TryParts(model, Snapshot(layer) with { IdentityTransform = true },
                    sprite.Offset, sprite.Scale, (float) sprite.Rotation.Theta, 1, 1, false,
                    out var ink, out var state))
                return false;
            composed.AddRange(ink);
            key += ":" + state;
        }
        parts = composed;
        return composed.Count is > 0 and <= 128;
    }
}
