using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool EmptyDisplayForm(EntityUid uid, SpriteComponent sprite)
    {
        if (!sprite.Visible || !sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || sprite.Color != Color.White || _sprites.GetPostShaders(sprite).Count != 0 ||
            sprite.Scale != Vector2.One || sprite.Offset != Vector2.Zero || sprite.Rotation != Angle.Zero ||
            !_sprites.LayerMapTryGet((uid, sprite), "mannequin", out var index, false) || index != 0 ||
            !_sprites.TryGetLayer((uid, sprite), index, out var basis, false) || !basis.Visible ||
            basis.State.Name != "mannequin" || basis.ActualState?.RsiDirections != RsiDirectionType.Dir4 ||
            basis.Texture != null || basis.Color != Color.White || basis.Shader != null || basis.ShaderPrototype != null ||
            basis.Scale != Vector2.One || basis.Offset != Vector2.Zero || basis.Rotation != Angle.Zero ||
            basis.DirOffset != SpriteComponent.DirectionOffset.None || basis.CopyToShaderParameters != null ||
            !CMU3DSourceReference.Matches(((ISpriteLayer) basis).ActualRsi?.Path.ToString(),
                "Structures/Decoration/mannequin.rsi"))
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer != basis && layer.Visible && (layer.Texture != null || layer.RsiState.IsValid))
                return false;
        }
        return true;
    }
}
