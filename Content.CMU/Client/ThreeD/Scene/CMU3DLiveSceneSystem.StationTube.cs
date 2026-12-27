using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Light;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryStationTube(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var post = model.ID == "CMU3DMapSmallPostLight";
        var directions = post ? RsiDirectionType.Dir1 : RsiDirectionType.Dir4;
        if (!sprite.Visible || sprite.NoRotation != post || sprite.SnapCardinals != post || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            sprite.Offset != (post ? Vector2.Zero : Vector2.UnitY) || sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            !_sprites.LayerMapTryGet((uid,sprite), PoweredLightLayers.Base, out var baseIndex, false) ||
            !_sprites.LayerMapTryGet((uid,sprite), PoweredLightLayers.Glow, out var glowIndex, false) ||
            baseIndex >= glowIndex || !_sprites.TryGetLayer((uid,sprite),baseIndex,out var basis,false) ||
            !_sprites.TryGetLayer((uid,sprite),glowIndex,out var glow,false) || !basis.Visible ||
            basis.Shader != null || basis.ShaderPrototype != null || basis.Color != Color.White ||
            basis.State.Name is not ("base" or "empty" or "broken" or "burned") ||
            glow.State.Name != "glow" || glow.ShaderPrototype != "unshaded")
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer != basis && layer != glow)
            {
                if (layer.Visible && (layer.RsiState.IsValid || layer.Texture != null))
                    return false;
                continue;
            }
            if (layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { DelayCount: 1 } state || state.RsiDirections != directions ||
                actual.AnimationFrame != 0 || actual.Texture != null ||
                actual.Scale != Vector2.One || actual.Offset != Vector2.Zero || actual.Rotation != Angle.Zero ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                !CMU3DSourceReference.Matches(((ISpriteLayer)actual).ActualRsi?.Path.ToString(),model.ReferenceRsi))
                return false;
        }
        var lit = glow.Visible && glow.Color.A > 0;
        if (lit && (basis.State.Name != "base" || glow.Color.A != 1))
            return false;
        var selected = lit ? glow : basis;
        var source = Snapshot(selected) with { IdentityTransform = true, Color = Color.White };
        if (!CMU3DSpriteAppearance.TryParts(model, source, sprite.Offset, sprite.Scale, 0, post ? 1 : 4, 1, false,
                out parts, out key))
            return false;
        if (lit && glow.Color != Color.White)
        {
            var tinted = new List<CMU3DModelPart>(parts.Count);
            foreach (var part in parts)
            {
                tinted.Add(part.Unshaded ? new CMU3DModelPart
                {
                    Label = part.Label, Min = part.Min, Max = part.Max, Color = part.Color * glow.Color,
                    Surface = part.Surface, SurfaceAxis = part.SurfaceAxis, Unshaded = true,
                } : part);
            }
            parts = tinted;
            key += glow.Color.ToHex();
        }
        return true;
    }
}
