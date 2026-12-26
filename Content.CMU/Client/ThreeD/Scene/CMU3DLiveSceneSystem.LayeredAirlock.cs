using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Doors.Components;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryLayeredAirlock(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart>? parts)
    {
        parts = null;
        if (sprite.Offset != model.GroundOffset || sprite.Scale != Vector2.One || sprite.NoRotation != model.PinnedAirlock ||
            sprite.Rotation != Angle.Zero || sprite.EnableDirectionOverride != (model.PinnedAirlock || model.FixedAirlockFacing) ||
            model.FixedAirlockFacing && sprite.DirectionOverride != Direction.East || sprite.SnapCardinals ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0)
            return false;
        if (!_sprites.LayerMapTryGet((uid, sprite), DoorVisualLayers.Base, out var index, false) ||
            !_sprites.TryGetLayer((uid, sprite), index, out var basis, false))
            return false;
        var geometry = new List<CMU3DModelPart>();
        var baseSeen = false;
        var clampSeen = false;
        var depth = 0;
        var rotation = _transform.GetWorldRotation(uid);
        foreach (var entry in sprite.AllLayers)
        {
            if (!entry.Visible || entry.Color.A <= 0 || !entry.RsiState.IsValid && entry.Texture == null)
                continue;
            if (entry is not SpriteComponent.Layer layer || layer.ActualState is not {} source || layer.State.Name is not {} name)
                return false;
            var rsi = layer.ActualRsi?.Path.ToString();
            var external = !CMU3DSourceReference.Matches(rsi, model.ReferenceRsi);
            if (model.DockingAirlockClamp && name == "docking-clamp")
            {
                if (external || baseSeen || clampSeen || layer.Offset != new Vector2(0, -1) ||
                    layer.Scale != Vector2.One || layer.Rotation != Angle.Zero || layer.Color != Color.White ||
                    layer.Texture != null || layer.Shader != null || layer.CopyToShaderParameters != null ||
                    source.DelayCount != 1 || (int)layer.EffectiveDirection(source, rotation, null) != model.ReferenceDirection)
                    return false;
                clampSeen = true;
                continue;
            }
            if (external)
            {
                if (rsi == null || source.RsiDirections is not (RsiDirectionType.Dir1 or RsiDirectionType.Dir4))
                    return false;
                var facing = model.FixedAirlockFacing && source.RsiDirections == RsiDirectionType.Dir1
                    ? (int)SourceCardinal(rotation)
                    : (int)layer.EffectiveDirection(source, rotation, model.FixedAirlockFacing ? sprite.DirectionOverride : null);
                var prefix=CMU3DSourceReference.Matches(rsi,model.AirlockOverlayRsi) ? "external" : CMU3DSourceReference.RelativePath(rsi);
                name = $"{prefix}/{facing}/{name}";
            }
            else if (model.PerLayerAirlockFacing && source.RsiDirections == RsiDirectionType.Dir4)
            {
                var facing = (int)layer.EffectiveDirection(source, rotation, null);
                if (facing != 0)
                    name = $"{model.ReferenceRsi}/{facing}/{name}";
            }
            if (!model.AirlockLayers.TryGetValue(name, out var state) ||
                layer.Scale != Vector2.One || layer.Offset != Vector2.Zero || layer.Rotation != Angle.Zero ||
                layer.Texture != null || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                layer.CopyToShaderParameters != null || layer.ShaderPrototype != null && layer.ShaderPrototype != "unshaded" ||
                layer.Shader != null && layer.ShaderPrototype == null || state.Frames.Count != source.DelayCount ||
                (uint)layer.AnimationFrame >= (uint)state.Frames.Count ||
                !external && !model.PerLayerAirlockFacing && source.RsiDirections != RsiDirectionType.Dir1 &&
                (int)layer.EffectiveDirection(source, rotation, sprite.EnableDirectionOverride ? sprite.DirectionOverride : null) != model.ReferenceDirection)
                return false;
            var isBase = layer == basis;
            if (!isBase && !baseSeen)
                return false;
            baseSeen |= isBase;
            var unlit = layer.ShaderPrototype == "unshaded";
            foreach (var original in state.Frames[layer.AnimationFrame].Parts)
            {
                var axis = original.SurfaceAxis == CMU3DSurfaceAxis.YZ ? 0 : 1;
                if (isBase)
                    geometry.Add(AirlockFace(original, axis, original.Min[axis], original.Max[axis], layer.Color, unlit));
                else
                {
                    var near = original.Min[axis] - depth * .004f;
                    var far = original.Max[axis] + depth * .004f;
                    geometry.Add(AirlockFace(original, axis, near-.002f, near, layer.Color, unlit));
                    geometry.Add(AirlockFace(original, axis, far, far+.002f, layer.Color, unlit));
                }
            }
            depth++;
        }
        parts = geometry;
        return baseSeen && clampSeen == model.DockingAirlockClamp && geometry.Count > 0 && geometry.Count <= 128;
    }

    private static CMU3DModelPart AirlockFace(CMU3DModelPart original, int axis, float near, float far, Color tint, bool unshaded)
    {
        var min = original.Min;
        var max = original.Max;
        min[axis] = near;
        max[axis] = far;
        return new CMU3DModelPart
        {
            Min = min,
            Max = max,
            Color = original.Color * tint,
            Label = original.Label,
            Surface = original.Surface,
            SurfaceAxis = original.SurfaceAxis,
            Unshaded = unshaded,
        };
    }
}
