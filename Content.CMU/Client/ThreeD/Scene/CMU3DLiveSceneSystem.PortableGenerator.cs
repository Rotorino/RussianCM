using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Power.Generator;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryPortableGenerator(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        Entity<SpriteComponent?> entity = (sprite.Owner, sprite);
        var layers = sprite.AllLayers.ToArray();
        if (sprite.Color != Color.White || sprite.EnableDirectionOverride || sprite.SnapCardinals ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count > 0 || layers.Length != 2 ||
            !_sprites.LayerMapTryGet(entity, GeneratorVisualLayers.Body, out var body, false) || body != 0 ||
            !_sprites.LayerMapTryGet(entity, GeneratorVisualLayers.Unlit, out var lamp, false) || lamp != 1 ||
            layers[0] is not SpriteComponent.Layer motor ||
            motor.ActualState is not { RsiDirections: RsiDirectionType.Dir1 } motorState ||
            motor.State.Name is not ("portgen3" or "portgen3on") ||
            !CMU3DSpriteAppearance.TryParts(model, Snapshot(motor), sprite.Offset, sprite.Scale,
                (float) sprite.Rotation.Theta, 1, motorState.DelayCount, false, out var casing, out var motorKey))
            return false;

        if (!layers[1].Visible)
        {
            parts = casing;
            key = motorKey;
            return true;
        }

        if (motor.State.Name != "portgen3on" || layers[1] is not SpriteComponent.Layer light ||
            light.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 3 } ||
            light.State.Name != "portgen3on_unlit" || light.ShaderPrototype != "unshaded" ||
            light.CopyToShaderParameters != null || light.DirOffset != SpriteComponent.DirectionOffset.None ||
            light.Scale != Vector2.One || light.Offset != Vector2.Zero || light.Rotation != Angle.Zero ||
            light.Texture != null ||
            !CMU3DSpriteAppearance.TryParts(model, Snapshot(light) with { IdentityTransform = true },
                sprite.Offset, sprite.Scale, (float) sprite.Rotation.Theta, 1, 3, false, out var lit, out var lampKey))
            return false;

        // Standalone lamp previews include the case. Only the indicator follows this layer's clock.
        parts = casing.Concat(lit.Where(p => p.Label == "Lamp")).ToArray();
        key = motorKey + ":" + lampKey;
        return parts.Count <= 128;
    }
}
