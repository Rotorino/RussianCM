using System.Numerics;
using Content.Client.Storage.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryMortuaryLayers(EntityUid uid, SpriteComponent sprite, Direction direction, out CMU3DButtonLayer layer)
    {
        layer = default;
        const string source = "CMU14/Yautja/Structures/sarcophagus.rsi";
        if (!sprite.Visible || !sprite.NoRotation || !sprite.EnableDirectionOverride || sprite.DirectionOverride != direction ||
            sprite.Color != Color.White || sprite.SnapCardinals || sprite.GranularLayersRendering ||
            _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), StorageVisualLayers.Base, out var baseIndex, false) ||
            !_sprites.LayerMapTryGet((uid, sprite), StorageVisualLayers.Door, out var doorIndex, false) || baseIndex >= doorIndex ||
            !_sprites.TryGetLayer((uid, sprite), baseIndex, out var body, false) ||
            !_sprites.TryGetLayer((uid, sprite), doorIndex, out var tray, false))
            return false;

        layer = Snapshot(body);
        var open = layer.State == "sarcophagus0";
        if ((!open && layer.State != "sarcophagus1") || !layer.Visible || !layer.IdentityTransform ||
            layer.Color != Color.White || layer.Rsi == null || !CMU3DSourceReference.Matches(layer.Rsi, source) ||
            body.ActualState is not { RsiDirections: RsiDirectionType.Dir4, DelayCount: 1 } || layer.Frame != 0 ||
            body.DirOffset != SpriteComponent.DirectionOffset.None || body.CopyToShaderParameters != null ||
            tray.Visible != open)
            return false;

        if (open && (tray.State.Name != "sarcomat" || ((ISpriteLayer) tray).ActualRsi is not { } rsi ||
            !CMU3DSourceReference.Matches(rsi.Path.ToString(), source) ||
            tray.ActualState is not { RsiDirections: RsiDirectionType.Dir4, DelayCount: 1 } || tray.AnimationFrame != 0 ||
            tray.Offset != new Vector2(0, direction == Direction.North ? 1 : -1) || tray.Color != Color.White ||
            tray.Scale != Vector2.One || tray.Rotation != Angle.Zero || tray.DirOffset != SpriteComponent.DirectionOffset.None ||
            tray.Texture != null || tray.Shader != null || tray.ShaderPrototype != null || tray.CopyToShaderParameters != null))
            return false;

        foreach (var other in sprite.AllLayers)
            if (other.Visible && other != body && other != tray)
                return false;
        return true;
    }

    internal bool TryMortuaryParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var direction = model.ID == "CMU3DHunterMortuaryCaseNorth" ? Direction.North : Direction.South;
        return model.ReferenceDirection == (direction == Direction.North ? 1 : 0) &&
               TryMortuaryLayers(uid, sprite, direction, out var layer) &&
               CMU3DSpriteAppearance.TryParts(model, layer, sprite.Offset, sprite.Scale, (float)sprite.Rotation.Theta,
                   4, 1, false, out parts, out key);
    }
}
