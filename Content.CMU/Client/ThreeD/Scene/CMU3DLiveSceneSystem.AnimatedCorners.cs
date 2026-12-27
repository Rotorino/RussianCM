using System.Linq;
using System.Numerics;
using Content.Client.IconSmoothing;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryAnimatedCorners(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart>? parts, out float gridYaw)
    {
        parts = null;
        gridYaw = 0;
        if (model.AnimatedCornerBase is not {} prefix || !TryComp(uid, out IconSmoothComponent? smooth) ||
            !smooth.Enabled || smooth.StateBase != prefix || smooth.Mode != IconSmoothingMode.Corners ||
            Transform(uid).GridUid is not {} grid || !TryAnimatedCornerParts(sprite, model, prefix, out parts))
            return false;
        gridYaw = (float)_transform.GetWorldRotation(grid).Theta;
        return true;
    }

    internal static bool TryAnimatedCornerParts(SpriteComponent sprite, CMU3DModelPrototype model,
        string prefix, out IReadOnlyList<CMU3DModelPart>? parts)
    {
        parts = null;
        if (model.CornerSurfaces.Length != 32 ||
            model.Parts.Count < 4 || sprite.Offset != Vector2.Zero || sprite.Scale != Vector2.One ||
            sprite.Rotation != Angle.Zero)
            return false;

        Span<int> states = new int[4];
        Span<int> frames = new int[4];
        // CMU14 - Charon supplies an extra aiwall0 below the four IconSmooth corners.
        // Every SE frame completely covers that original layer.
        var hasBase = model.ID == "CMU3DCharonAICoreHull" && sprite.AllLayers.Count() == 5;
        var index = -1;
        var seen = 0;
        foreach (var entry in sprite.AllLayers)
        {
            index++;
            if (!entry.Visible || entry.Color.A <= 0 || !entry.RsiState.IsValid && entry.Texture == null)
                continue;
            if (entry is not SpriteComponent.Layer layer || layer.ActualState is not { RsiDirections: RsiDirectionType.Dir4 } state ||
                !CMU3DSourceReference.Matches(entry.ActualRsi?.Path.ToString(), model.ReferenceRsi) ||
                !Snapshot(layer).IdentityTransform || layer.CopyToShaderParameters != null || layer.Color != Color.White)
                return false;
            var name = layer.State.Name;
            var corner = layer.DirOffset switch
            {
                SpriteComponent.DirectionOffset.None => 0,
                SpriteComponent.DirectionOffset.CounterClockwise => 1,
                SpriteComponent.DirectionOffset.Flip => 2,
                SpriteComponent.DirectionOffset.Clockwise => 3,
                _ => -1,
            };
            if (hasBase && index == 0 && corner == 0 && name == "aiwall0")
                continue;
            if (corner < 0 || (seen & (1 << corner)) != 0 || name == null || name.Length != prefix.Length + 1 ||
                !name.StartsWith(prefix, StringComparison.Ordinal) || name[^1] is < '0' or > '7' ||
                state.DelayCount != 1 && state.DelayCount != model.LiquidCornerFrames.Count + 1 ||
                (uint)layer.AnimationFrame >= (uint)state.DelayCount)
                return false;
            seen |= 1 << corner;
            states[corner] = name[^1] - '0';
            frames[corner] = layer.AnimationFrame;
        }
        if (seen != 15)
            return false;
        parts = CMU3DSceneLayout.CornerParts(model, states, frames);
        return true;
    }
}
