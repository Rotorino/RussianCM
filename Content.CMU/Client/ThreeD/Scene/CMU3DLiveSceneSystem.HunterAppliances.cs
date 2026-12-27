using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryHunterAppliance(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.NoRotation || !sprite.EnableDirectionOverride || sprite.DirectionOverride != Direction.South ||
            sprite.SnapCardinals || sprite.Color != Color.White || sprite.GranularLayersRendering ||
            _sprites.GetPostShaders(sprite).Count != 0)
            return false;

        SpriteComponent.Layer? front = null;
        var index = 0;
        foreach (var raw in sprite.AllLayers)
        {
            if (raw is not SpriteComponent.Layer layer)
                return false;
            var position = index++;
            if (!layer.Visible)
                continue;
            var unlit = position == 1 || position == 3;
            if (layer.Color != Color.White || layer.Offset != Vector2.Zero || layer.Scale != Vector2.One ||
                layer.Rotation != Angle.Zero || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                layer.CopyToShaderParameters != null || layer.Texture != null ||
                (unlit ? layer.ShaderPrototype != "unshaded" : layer.Shader != null || layer.ShaderPrototype != null) ||
                layer.ActualState is not { RsiDirections: RsiDirectionType.Dir1 } ||
                !CMU3DSourceReference.Matches(((ISpriteLayer)layer).ActualRsi?.Path.ToString(), model.ReferenceRsi) ||
                layer.State.Name is not { } state || !model.SpriteStates.ContainsKey(state))
                return false;
            front = layer;
        }
        // Stock powered faces cover the base, except the dinnerware slots
        // whose underlying paint is included in each corresponding frame.
        if (front?.ActualState == null)
            return false;
        var sample = Snapshot(front) with { IdentityTransform = true };
        if (!CMU3DSpriteAppearance.TryParts(model, sample, sprite.Offset, sprite.Scale,
                (float)sprite.Rotation.Theta, 1, front.ActualState.DelayCount, false, out parts, out key))
            return false;
        return parts.All(p => p.Unshaded == (front.ShaderPrototype == "unshaded") || p.Label == "foot");
    }
}
