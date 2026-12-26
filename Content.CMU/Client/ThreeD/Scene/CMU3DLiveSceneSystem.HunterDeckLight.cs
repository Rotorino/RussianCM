using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal static bool TryHunterDeckLight(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart>? parts)
    {
        parts = null;
        if (!sprite.EnableDirectionOverride || sprite.Offset != model.GroundOffset ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero || model.Parts.Count == 0)
            return false;
        var facing = sprite.DirectionOverride switch
        {
            Direction.South => 0, Direction.North => 1, Direction.East => 2, Direction.West => 3, _ => -1,
        };
        if (facing != model.ReferenceDirection)
            return false;
        foreach (var entry in sprite.AllLayers)
        {
            if (!entry.Visible || entry.Color.A <= 0 || !entry.RsiState.IsValid && entry.Texture == null)
                continue;
            if (parts != null || entry is not SpriteComponent.Layer layer || layer.ActualState is not {} state ||
                layer.Texture != null || layer.Scale != Vector2.One || layer.Offset != Vector2.Zero ||
                layer.Rotation != Angle.Zero || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                layer.CopyToShaderParameters != null || layer.State.Name != model.ReferenceState ||
                layer.Color != model.ReferenceTint || !CMU3DSourceReference.Matches(entry.ActualRsi?.Path.ToString(), model.ReferenceRsi))
                return false;
            if (model.Parts[0].Unshaded)
            {
                if (layer.ShaderPrototype != "unshaded" || !sprite.NoRotation || state.RsiDirections != RsiDirectionType.Dir4 ||
                    state.DelayCount != 1 || layer.AnimationFrame != 0)
                    return false;
                parts = model.Parts;
            }
            else
            {
                if (layer.Shader != null || layer.ShaderPrototype != null || sprite.NoRotation ||
                    state.RsiDirections != RsiDirectionType.Dir1 ||
                    !model.SpriteStates.TryGetValue(model.ReferenceState!, out var pose) ||
                    pose.Frames.Count != state.DelayCount || (uint)layer.AnimationFrame >= (uint)pose.Frames.Count)
                    return false;
                parts = pose.Frames[layer.AnimationFrame].Parts;
            }
        }
        return parts != null;
    }
}
