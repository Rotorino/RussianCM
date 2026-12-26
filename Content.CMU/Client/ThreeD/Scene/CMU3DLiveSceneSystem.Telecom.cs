using System.Numerics;
using Content.Shared._RMC14.Synth;
using Content.Client.Power;
using Content.Shared.Toggleable;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryTelecomParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model, string powered,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        if (_sprites.LayerMapTryGet((uid, sprite), PowerDeviceVisualLayers.Powered, out var index, false))
            return TryCaseOverlay(uid, sprite, model, index, model.ReferenceState, powered, out parts, out key);
        parts = [];
        key = string.Empty;
        return false;
    }

    internal bool TrySubstationParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var wall = model.ReferencePrototype == "SubstationWallBasic";
        if (!sprite.Visible || sprite.NoRotation || sprite.SnapCardinals == wall || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.TryGetLayer((uid, sprite), 1, out var screen, false))
            return false;
        var direction = wall ? RsiDirectionType.Dir4 : RsiDirectionType.Dir1;
        var index = 0;
        foreach (var layer in sprite.AllLayers)
        {
            var state = index switch
            {
                0 => wall ? "substation_wall" : "substation",
                1 => wall ? "screen_wall" : "screen",
                2 when !wall => "full",
                _ => null,
            };
            if (state == null || layer is not SpriteComponent.Layer actual || !actual.Visible ||
                actual.State.Name != state || actual.ActualState?.RsiDirections != direction ||
                actual.ActualState?.DelayCount != (index == 1 ? 4 : 1) ||
                actual.Color != Color.White || actual.Scale != Vector2.One || actual.Offset != Vector2.Zero ||
                actual.Rotation != Angle.Zero || actual.Texture != null || actual.CopyToShaderParameters != null ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None ||
                !CMU3DSourceReference.Matches(Snapshot(actual).Rsi, model.ReferenceRsi) ||
                (index == 0 ? actual.Shader != null || actual.ShaderPrototype != null : actual.ShaderPrototype != "unshaded"))
                return false;
            index++;
        }
        return index == (wall ? 2 : 3) && CMU3DSpriteAppearance.TryParts(model,
            Snapshot(screen) with { IdentityTransform = true }, sprite.Offset, sprite.Scale,
            (float) sprite.Rotation.Theta, wall ? 4 : 1, 4, false, out parts, out key);
    }

    internal bool TrySynthStationParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || !sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), RMCSyntheticMaintenanceStationLayers.Base, out var basis, false) ||
            !_sprites.LayerMapTryGet((uid, sprite), RMCSyntheticMaintenanceStationLayers.Charge, out var slot, false) ||
            basis >= slot || !_sprites.TryGetLayer((uid, sprite), basis, out var shell, false) ||
            !_sprites.TryGetLayer((uid, sprite), slot, out var gauge, false) ||
            shell.State.Name is not ("borgcharger0" or "borgcharger1" or "borgcharger2") ||
            gauge.State.Name is not ("statn_c0" or "statn_c20" or "statn_c60" or "statn_c80" or "statn_c100") ||
            !shell.Visible || !gauge.Visible || gauge.ShaderPrototype != "unshaded" ||
            gauge.Scale != Vector2.One || gauge.Offset != Vector2.Zero || gauge.Rotation != Angle.Zero ||
            gauge.Texture != null || gauge.Color != Color.White)
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (!layer.Visible)
                continue;
            if (layer is not SpriteComponent.Layer actual || actual != shell && actual != gauge ||
                actual.CopyToShaderParameters != null || actual.DirOffset != SpriteComponent.DirectionOffset.None ||
                actual.ActualState?.RsiDirections != RsiDirectionType.Dir1)
                return false;
        }

        // The two layers run independent clocks. Each charge pose ends with
        // the single unshaded indicator used to replace the full default.
        if (!CMU3DSpriteAppearance.TryParts(model, Snapshot(shell), sprite.Offset, sprite.Scale,
                (float) sprite.Rotation.Theta, 1, shell.ActualState!.DelayCount, false, out var body, out var status) ||
            !CMU3DSpriteAppearance.TryParts(model, Snapshot(gauge) with { IdentityTransform = true },
                sprite.Offset, sprite.Scale, (float) sprite.Rotation.Theta, 1, gauge.ActualState!.DelayCount, false,
                out var charge, out var level) ||
            body[^1].Label != "Charge indicator" || charge[^1].Label != "Charge indicator")
            return false;
        var assembly = new List<CMU3DModelPart>(body);
        assembly[^1] = charge[^1];
        parts = assembly;
        key = status + "/" + level;
        return true;
    }

    internal bool TryTrayParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!_sprites.LayerMapTryGet((uid, sprite), "cover", out var coverIndex, false) ||
            !_sprites.LayerMapTryGet((uid, sprite), "empty", out var insertIndex, false) ||
            coverIndex != 1 || insertIndex != 2 ||
            !_sprites.TryGetLayer((uid, sprite), insertIndex, out var insert, false) ||
            !_sprites.TryGetLayer((uid, sprite), coverIndex, out var cover, false) ||
            insert.Visible && cover.Visible)
            return false;
        return TryCaseOverlay(uid, sprite, model, insert.Visible ? insertIndex : coverIndex,
            "surgical_tray_base", insert.Visible ? "surgical_tray_empty" : "surgical_tray_cover", out parts, out key);
    }

    internal bool TryGarmentParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), "light", out var index, false) || index != 2 ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var basis, false) ||
            !_sprites.TryGetLayer((uid, sprite), 1, out var lamp, false) ||
            !_sprites.TryGetLayer((uid, sprite), index, out var light, false) ||
            !basis.Visible || !lamp.Visible || basis.State.Name != "icon" || lamp.State.Name != "lamp-off" ||
            light.State.Name != "lamp-on")
            return false;
        foreach (var layer in sprite.LayerData)
        {
            if (layer != basis && layer != lamp && layer != light)
            {
                if (layer.Visible)
                    return false;
                continue;
            }
            var sample = Snapshot(layer);
            var rsi = layer == basis ? model.ReferenceRsi : "_RMC14/Objects/Clothing/OuterClothing/Armor/armor_overlays.rsi";
            if (!sample.IdentityTransform || sample.Color != Color.White || layer.CopyToShaderParameters != null ||
                layer.DirOffset != SpriteComponent.DirectionOffset.None || layer.ActualState?.RsiDirections != (layer == basis ? RsiDirectionType.Dir1 : RsiDirectionType.Dir4) ||
                layer.ActualState?.DelayCount != (layer == light ? 4 : 1) || !CMU3DSourceReference.Matches(sample.Rsi, rsi))
                return false;
        }
        var pose = Snapshot(basis) with { State = light.Visible ? "lamp-on" : "icon", Frame = light.Visible ? light.AnimationFrame : 0 };
        return CMU3DSpriteAppearance.TryParts(model, pose, sprite.Offset, sprite.Scale,
            (float) sprite.Rotation.Theta, 1, light.Visible ? 4 : 1, false, out parts, out key);
    }

    internal bool TryWeldingParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        // GenericVisualizer reserves an additional layer over the unmapped icon.
        // The disabled overlay repeats the original opaque icon.
        if (_sprites.LayerMapTryGet((uid, sprite), ToggleableVisuals.Layer, out var index, false))
            return TryCaseOverlay(uid, sprite, model, index, "icon", null, out parts, out key, repeatedBase: true);
        return TrySpriteParts(sprite, model, out parts, out key);
    }

    // A null overlay state allows any authored overlay other than the case itself.
    internal bool TryCaseOverlay(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model, int index,
        string? caseState, string? overlayState, out IReadOnlyList<CMU3DModelPart> parts, out string key,
        bool noRotation = false, bool repeatedBase = false)
    {
        parts = [];
        key = string.Empty;
        var mixer = model.ID == "CMU3DMapMixerCase";
        var medical = mixer || model.ID == "CMU3DMapMedPanelDispenser";
        var snapped = medical;
        if (!sprite.Visible || sprite.NoRotation != noRotation || sprite.SnapCardinals != snapped || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            index <= 0 ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var basis, false) ||
            !_sprites.TryGetLayer((uid, sprite), index, out var light, false) || !basis.Visible ||
            basis.State.Name != caseState || light.State.Name is not { } state || (!repeatedBase && state == caseState) ||
            (overlayState != null ? state != overlayState : !model.SpriteStates.ContainsKey(state)) ||
            basis.ActualState?.DelayCount != 1 || light.ActualState == null)
            return false;
        foreach (var layer in sprite.AllLayers)
            if (layer.Visible && layer != basis && layer != light &&
                (layer.RsiState.IsValid || layer.Texture != null))
                return false;
        if (medical && (index != 1 || light.ShaderPrototype != "unshaded" ||
                        light.Texture != null || light.Offset != System.Numerics.Vector2.Zero ||
                        light.Scale != System.Numerics.Vector2.One || light.Rotation != Angle.Zero ||
                        light.ActualState?.DelayCount != (mixer ? 8 : 1)))
            return false;
        foreach (var layer in new[] { basis, light })
        {
            var sample = Snapshot(layer);
            if ((!sample.IdentityTransform && !(medical && layer == light)) || sample.Color != Color.White || layer.CopyToShaderParameters != null ||
                layer.DirOffset != SpriteComponent.DirectionOffset.None || layer.ActualState?.RsiDirections != RsiDirectionType.Dir1 ||
                !CMU3DSourceReference.Matches(sample.Rsi, model.ReferenceRsi))
                return false;
        }
        var selected = light.Visible ? light : basis;
        var snapshot = Snapshot(selected);
        if (medical && light.Visible)
            snapshot = snapshot with { IdentityTransform = true };
        return CMU3DSpriteAppearance.TryParts(model, snapshot, sprite.Offset, sprite.Scale,
            (float) sprite.Rotation.Theta, 1, selected.ActualState!.DelayCount, false, out parts, out key);
    }

    internal static string? TelecomOverlay(string id) => id switch
    {
        "CMU3DMapMixerCase" => "mixer_screens",
        "CMU3DMapMedPanelDispenser" => "onlight",
        "CMU3DMapAIProcessor" => "processor",
        "CMU3DMapAIBioscan" => "bio_processor",
        "CMU3DMapAIHermes" => "apollo_processor",
        "CMU3DMapAISubstrate" => "substrate",
        // CMU14 prior: "CMU3DMapAICPU" => "cpu",
        "CMU3DMapAICPU" or "CMU3DMapObjectiveCPU" => "cpu",
        "CMU3DMapAIWhiteSensor" => "sensor_comp1",
        "CMU3DMapTelecomOSServerBox" => "WY_server_on",
        "CMU3DMapTelecomHub" => "hub",
        "CMU3DMapTelecomBroadcaster" => "broadcaster",
        "CMU3DMapTelecomRelay" => "relay",
        "CMU3DMapTelecomSensorComputer3" => "sensor_comp3",
        _ => null
    };
}
