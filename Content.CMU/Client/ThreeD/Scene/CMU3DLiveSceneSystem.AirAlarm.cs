using System.Linq;
using System.Numerics;
using Content.Client.Wires.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryAirAlarmLayers(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        Entity<SpriteComponent?> entity = (sprite.Owner, sprite);
        var layers = sprite.AllLayers.ToArray();
        if (sprite.Color != Color.White || sprite.EnableDirectionOverride || layers.Length != 3 ||
            !_sprites.LayerMapTryGet(entity, "airAlarmState", out var lamp, false) || lamp != 1 ||
            !_sprites.LayerMapTryGet(entity, WiresVisualLayers.MaintenancePanel, out var cover, false) ||
            cover != 2 || !layers[0].Visible)
            return false;
        var composed = new List<CMU3DModelPart>();
        for (var i = 0; i < layers.Length; i++)
        {
            if (!layers[i].Visible)
                continue;
            if (layers[i] is not SpriteComponent.Layer layer ||
                layer.ActualState is not { RsiDirections: RsiDirectionType.Dir4 } state ||
                layer.CopyToShaderParameters != null || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                layer.Scale != Vector2.One || layer.Offset != Vector2.Zero || layer.Rotation != Angle.Zero ||
                layer.Texture != null || (i == 1 ? layer.ShaderPrototype != "unshaded" :
                    layer.Shader != null || layer.ShaderPrototype != null) ||
                (i, layer.State.Name) is not ((0, "base") or (1, "alarm0" or "alarm1" or "alarm2") or (2, "panel")) ||
                !CMU3DSpriteAppearance.TryParts(model, Snapshot(layer) with { IdentityTransform = true },
                    sprite.Offset, sprite.Scale, (float) sprite.Rotation.Theta, 4, state.DelayCount,
                    false, out var pose, out var frame))
                return false;
            if (i == 0)
                composed.AddRange(pose);
            else
                composed.AddRange(pose.Where(p => p.Label == layer.State.Name));
            key += ":" + frame;
        }
        parts = composed;
        return composed.Count is > 0 and <= 128;
    }
}
