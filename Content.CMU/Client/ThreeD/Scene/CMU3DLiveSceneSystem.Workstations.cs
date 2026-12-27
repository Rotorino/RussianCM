using System.Numerics;
using Content.Client.Wires.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryWorkstationParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var screen = model.ReferenceState;
        var keys = screen switch
        {
            "aiupload" or "allocate" or "comm" or "dna" or "generic" => "generic_keys",
            "request" or "request-eng" or "request-med" or "request-sci" or "request-sec" => "generic_keys",
            "request-srv" or "salvjob" or "shuttle" or "solar_screen" or "transfer" => "generic_keys",
            "alert-0" or "tank" => "atmos_key",
            "artifact" or "bounty" or "cameras" or "mining" => "tech_key",
            "comm_syndie" or "syndishuttle" => "syndie_key",
            "crew" or "medcomp" => "med_key",
            "id" => "id_key",
            "power_monitor" => "power_key",
            "rdcomp" or "robot" => "rd_key",
            "service" => "service_keys",
            _ => null,
        };
        if (keys == null || !sprite.Visible || sprite.NoRotation || sprite.SnapCardinals ||
            sprite.EnableDirectionOverride || sprite.GranularLayersRendering || sprite.Color != Color.White ||
            _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), WiresVisualLayers.MaintenancePanel, out var panel, false) ||
            panel != 4 || !_sprites.TryGetLayer((uid, sprite), 2, out var display, false))
            return false;

        var index = 0;
        SpriteComponent.Layer? selected = null;
        foreach (var layer in sprite.AllLayers)
        {
            var expected = index switch
            {
                0 => "computer",
                1 => "generic_keyboard",
                2 => screen,
                3 => keys,
                _ => "generic_panel_open",
            };
            if (index > panel || layer is not SpriteComponent.Layer actual ||
                index < panel && (!_sprites.LayerMapTryGet((uid, sprite), HunterHealthComputerLayers[index],
                    out var slot, false) || slot != index) ||
                actual.State.Name != expected || actual.ActualState?.RsiDirections != RsiDirectionType.Dir4 ||
                index != 2 && actual.ActualState.DelayCount != 1 ||
                actual.Color != Color.White || actual.Texture != null || actual.CopyToShaderParameters != null ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.Scale != Vector2.One ||
                actual.Rotation != Angle.Zero || actual.Offset != Vector2.Zero ||
                !CMU3DSourceReference.Matches(((ISpriteLayer) actual).ActualRsi?.Path.ToString(), model.ReferenceRsi))
                return false;

            // An opened maintenance panel or an altered overlay stays with the native visualizer.
            if (index != 2 && actual.Visible != (index != panel))
                return false;
            if (index is 2 or 3 && display.Visible)
            {
                if (actual.ShaderPrototype != "unshaded")
                    return false;
            }
            else if (index == 3)
            {
                if (actual.ShaderPrototype != "shaded" &&
                    !(screen == "mining" && actual.ShaderPrototype == null && actual.Shader == null))
                    return false;
            }
            else if (index != 2 && (actual.ShaderPrototype != null || actual.Shader != null))
                return false;
            if (index == (display.Visible ? 2 : 0))
                selected = actual;
            index++;
        }
        if (index != panel + 1 || selected == null)
            return false;
        var source = Snapshot(selected) with { IdentityTransform = true };
        return CMU3DSpriteAppearance.TryParts(model, source, sprite.Offset, sprite.Scale,
            (float) sprite.Rotation.Theta, 4, selected.ActualState!.DelayCount, false, out parts, out key);
    }
}
