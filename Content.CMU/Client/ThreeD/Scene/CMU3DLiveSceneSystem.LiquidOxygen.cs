using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryLiquidOxygenLayers(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (sprite.Color != Color.White)
            return false;

        var result = new List<CMU3DModelPart>();
        var index = -1;
        foreach (var candidate in sprite.AllLayers)
        {
            index++;
            if (!candidate.Visible)
                continue;
            if (candidate is not SpriteComponent.Layer layer ||
                layer.ActualState is not { RsiDirections: RsiDirectionType.Dir1 } state ||
                layer.CopyToShaderParameters != null || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                layer.Scale != Vector2.One || layer.Offset != Vector2.Zero || layer.Rotation != Angle.Zero ||
                layer.Texture != null)
                return false;
            var name = layer.State.Name;
            var slot = name switch
            {
                "blue" when index == 0 => "",
                "locked" or "unlocked" => "locked",
                "can-o0" or "can-o1" or "can-o2" or "can-o3" => "pressureLight",
                "can-open" => "tankInserted",
                "can-connector" => "connectedToPort",
                _ => null,
            };
            if (slot == null || slot.Length > 0 &&
                (!_sprites.LayerMapTryGet((uid, sprite), slot, out var mapped, false) || mapped != index))
                return false;
            if (slot is "pressureLight" or "locked" ? layer.ShaderPrototype != "unshaded" :
                layer.Shader != null || layer.ShaderPrototype != null)
                return false;
            if (!CMU3DSpriteAppearance.TryParts(model, Snapshot(layer) with { IdentityTransform = true },
                    sprite.Offset, sprite.Scale, (float) sprite.Rotation.Theta, 1, state.DelayCount, false,
                    out var pose, out var frame))
                return false;
            // Standalone previews contain a shell and a default lock. Select each live layer once.
            result.AddRange(pose.Where(part => part.Label == name));
            key += ":" + frame;
        }
        parts = result;
        return result.Count is > 0 and <= 128;
    }
}
