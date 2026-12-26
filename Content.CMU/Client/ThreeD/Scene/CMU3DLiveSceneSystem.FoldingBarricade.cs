using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryFoldingBarricade(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart>? parts)
    {
        parts = null;
        if (sprite.Scale != Vector2.One || sprite.Offset != Vector2.Zero || sprite.Rotation != Angle.Zero ||
            sprite.NoRotation || sprite.EnableDirectionOverride || sprite.GranularLayersRendering ||
            sprite.SnapCardinals || _sprites.GetPostShaders(sprite).Count > 0)
            return false;
        var geometry = new List<CMU3DModelPart>();
        var previous = -1;
        var rotation = _transform.GetWorldRotation(uid);
        foreach (var entry in sprite.AllLayers)
        {
            if (!entry.Visible || entry.Color.A == 0 || !entry.RsiState.IsValid && entry.Texture == null)
                continue;
            if (entry is not SpriteComponent.Layer layer || layer.State.Name is not {} name ||
                layer.ActualState is not { RsiDirections: RsiDirectionType.Dir4 } source ||
                (int)layer.EffectiveDirection(source, rotation, null) != model.ReferenceDirection ||
                !BarricadeSnapshot(layer).IdentityTransform || layer.Color != Color.White ||
                layer.CopyToShaderParameters != null || !model.FoldingBarricadeLayers.TryGetValue(name, out var stream) ||
                stream.Frames.Count != source.DelayCount || (uint)layer.AnimationFrame >= (uint)stream.Frames.Count)
                return false;
            var rsi = layer.ActualRsi?.Path.ToString();
            var order = name == "acid" ? 1 : name.EndsWith("_wire", StringComparison.Ordinal) ? 2 : 0;
            var expected = order switch
            {
                0 => model.ReferenceRsi,
                1 => "_RMC14/Effects/xeno_spray_acid.rsi",
                _ => "_RMC14/Structures/Walls/Barricades/barricade.rsi",
            };
            if (!CMU3DSourceReference.Matches(rsi, expected) || order <= previous || previous == -1 && order != 0)
                return false;
            geometry.AddRange(stream.Frames[layer.AnimationFrame].Parts);
            previous = order;
        }
        parts = geometry;
        return previous >= 0;
    }
}
