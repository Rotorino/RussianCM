using System.Numerics;
using Content.Client.IconSmoothing;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Client.Utility;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private static RsiDirection SourceCardinal(Angle rotation) =>
        SpriteComponent.Layer.GetDirection(RsiDirectionType.Dir4, rotation.Reduced().FlipPositive());

    private static float ResidualSpriteYaw(Angle rotation, RsiDirection cardinal)
    {
        var turn = cardinal switch { RsiDirection.East => 1, RsiDirection.North => 2, RsiDirection.West => -1, _ => 0 };
        return (float)rotation.Theta - turn * MathF.PI / 2;
    }

    internal bool TryGrilleParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart>? parts, out float yaw)
    {
        parts = null;
        yaw = 0;
        if (!TryComp<IconSmoothComponent>(uid, out var smooth) || !smooth.Enabled ||
            sprite.Offset != Vector2.Zero || sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0)
            return false;

        var rotation = _transform.GetWorldRotation(uid);
        var direction = SourceCardinal(rotation);
        yaw = ResidualSpriteYaw(rotation, direction);
        var geometry = new List<CMU3DModelPart>();
        var bases = 0;
        foreach (var entry in sprite.AllLayers)
        {
            if (!entry.Visible || entry.Color.A == 0 || !entry.RsiState.IsValid && entry.Texture == null)
                continue;
            if (entry is not SpriteComponent.Layer layer || layer.ActualState is not {} state ||
                layer.Color != Color.White || layer.Offset != Vector2.Zero || layer.Scale != Vector2.One ||
                layer.Rotation != Angle.Zero || layer.Texture != null || layer.CopyToShaderParameters != null)
                return false;
            var rsi = layer.ActualRsi?.Path.ToString();
            int facing;
            if (CMU3DSourceReference.Matches(rsi, model.ReferenceRsi) &&
                layer.Shader == null && state.RsiDirections == RsiDirectionType.Dir4)
            {
                facing = (int) direction.OffsetRsiDir(layer.DirOffset);
                bases++;
            }
            else if (CMU3DSourceReference.Matches(rsi, "Effects/electricity.rsi") &&
                     layer.ShaderPrototype == "unshaded" && state.RsiDirections == RsiDirectionType.Dir1)
                facing = (int) direction;
            else
                return false;
            if (!model.GrilleLayers.TryGetValue($"{layer.State.Name}/{facing}", out var stream) ||
                stream.Frames.Count != state.DelayCount || (uint)layer.AnimationFrame >= (uint)stream.Frames.Count)
                return false;
            geometry.AddRange(stream.Frames[layer.AnimationFrame].Parts);
        }
        parts = geometry;
        // Four visible corner layers together can exceed the standalone per-frame limit.
        return bases == (smooth.Mode == IconSmoothingMode.Corners ? 4 : 1) && geometry.Count is > 0 and <= 192;
    }
}
