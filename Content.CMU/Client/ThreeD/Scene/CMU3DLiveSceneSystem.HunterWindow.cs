using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal static bool TryHunterWindow(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart>? parts)
    {
        parts = null;
        if (!sprite.EnableDirectionOverride || !sprite.NoRotation || sprite.Scale != Vector2.One ||
            sprite.Offset != Vector2.Zero || sprite.Rotation != Angle.Zero)
            return false;
        var direction = sprite.DirectionOverride switch
        {
            Direction.South => 0, Direction.North => 1, Direction.East => 2, Direction.West => 3, _ => -1,
        };
        if (direction != model.ReferenceDirection)
            return false;
        foreach (var entry in sprite.AllLayers)
        {
            if (!entry.Visible || entry.Color.A <= 0 || !entry.RsiState.IsValid && entry.Texture == null)
                continue;
            if (parts != null || entry is not SpriteComponent.Layer layer ||
                layer.State.Name is not {} name || !model.HunterWindowStates.TryGetValue(name, out var state) ||
                !CMU3DSourceReference.Matches(layer.ActualRsi?.Path.ToString(), model.ReferenceRsi) ||
                layer.ActualState?.RsiDirections != (name == model.ReferenceState ? RsiDirectionType.Dir4 : RsiDirectionType.Dir1) ||
                !Snapshot(layer).IdentityTransform || layer.Color != Color.FromHex("#912727") || layer.AnimationFrame != 0)
                return false;
            parts = state;
        }
        return parts != null;
    }
}
