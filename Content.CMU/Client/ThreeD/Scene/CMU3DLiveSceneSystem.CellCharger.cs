using System.Linq;
using Content.Client.PowerCell;
using Content.Client.Wires.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryCellCharger(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        Entity<SpriteComponent?> entity = (sprite.Owner, sprite);
        var layers = sprite.AllLayers.ToArray();
        if (sprite.Color != Color.White || sprite.EnableDirectionOverride || layers.Length != 3 ||
            !_sprites.LayerMapTryGet(entity, PowerChargerVisualLayers.Base, out var main, false) || main != 0 ||
            !_sprites.LayerMapTryGet(entity, PowerChargerVisualLayers.Light, out var lamp, false) || lamp != 1 ||
            !_sprites.LayerMapTryGet(entity, WiresVisualLayers.MaintenancePanel, out var panel, false) || panel != 2 ||
            layers[0] is not SpriteComponent.Layer body || layers[1] is not SpriteComponent.Layer light ||
            layers[2] is not SpriteComponent.Layer cover || body.State.Name is not ("empty" or "full") ||
            body.Shader != null || body.ShaderPrototype != null || cover.Shader != null || cover.ShaderPrototype != null ||
            !Select(body, out var frame, out var clock))
            return false;

        if (light.Visible)
        {
            if (light.ShaderPrototype != "unshaded" || light.State.Name is not
                ("light-off" or "light-empty" or "light-charged" or "light-charging") ||
                !Select(light, out var lit, out var timing))
                return false;
            if (light.State.Name != "light-off")
            {
                if ((light.State.Name == "light-empty") != (body.State.Name == "empty"))
                    return false;
                frame = lit;
            }
            clock += ":" + timing;
        }
        if (cover.Visible)
        {
            if (cover.State.Name != "open" || !Select(cover, out var open, out var panelKey))
                return false;
            // The last layer occupies exactly the four gauge strips, even while charging.
            frame = frame.Where(p => p.Label != "Gauge").Concat(open.Where(p => p.Label == "Gauge")).ToArray();
            clock += ":" + panelKey;
        }
        parts = frame;
        key = clock;
        return true;

        bool Select(SpriteComponent.Layer layer, out IReadOnlyList<CMU3DModelPart> selected, out string timing)
        {
            selected = [];
            timing = string.Empty;
            return layer.CopyToShaderParameters == null && layer.DirOffset == SpriteComponent.DirectionOffset.None &&
                   layer.ActualState is { RsiDirections: RsiDirectionType.Dir1 } state &&
                   layer.Scale == System.Numerics.Vector2.One && layer.Offset == System.Numerics.Vector2.Zero &&
                   layer.Rotation == Angle.Zero && layer.Texture == null &&
                   CMU3DSpriteAppearance.TryParts(model, Snapshot(layer) with { IdentityTransform = true }, sprite.Offset, sprite.Scale,
                       (float) sprite.Rotation.Theta, 1, state.DelayCount, false, out selected, out timing);
        }
    }
}
