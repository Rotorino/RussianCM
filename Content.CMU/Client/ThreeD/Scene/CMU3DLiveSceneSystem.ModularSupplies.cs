using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    // A lid can cover ammunition that remains visible to the source renderer.
    // Match all visible layers in draw order, including the secondary color overlay.
    private bool TryModularSupply(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (model.ReferencePrototype is not { } source ||
            MetaData(sprite.Owner).EntityPrototype?.ID != source ||
            !ModularSupplyData.BySource.TryGetValue(source, out var poses) ||
            !sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            sprite.Offset != Vector2.Zero || sprite.GranularLayersRendering ||
            _sprites.GetPostShaders(sprite).Count != 0)
            return false;

        foreach (var (state, recipe) in poses)
        {
            var index = 0;
            var matched = true;
            CMU3DButtonLayer selected = default;
            // AllLayers exposes ISpriteLayer. Validate the concrete layer before taking its snapshot.
            foreach (var entry in sprite.AllLayers)
            {
                if (!entry.Visible)
                    continue;
                if (entry is not SpriteComponent.Layer layer)
                    return false;
                if (index >= recipe.Length)
                {
                    matched = false;
                    break;
                }

                var expected = ModularSupplyData.Layers[recipe[index++]];
                var snapshot = Snapshot(layer);
                if (snapshot.State != expected.State || snapshot.Color != expected.Tint ||
                    !snapshot.IdentityTransform || snapshot.Frame != 0 ||
                    layer.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                    layer.CopyToShaderParameters != null || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                    !CMU3DSourceReference.Matches(snapshot.Rsi, model.ReferenceRsi))
                {
                    matched = false;
                    break;
                }

                if (snapshot.State == state)
                    selected = snapshot;
            }

            if (!matched || index != recipe.Length || selected.State != state)
                continue;
            // Per-layer tints are already baked into the composite textures.
            return CMU3DSpriteAppearance.TryParts(model, selected with { Color = Color.White },
                sprite.Offset, sprite.Scale, (float) sprite.Rotation.Theta, 1, 1, false, out parts, out key);
        }
        return false;
    }
}
