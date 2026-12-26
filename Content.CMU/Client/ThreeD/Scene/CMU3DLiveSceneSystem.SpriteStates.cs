using System.Linq;
using System.Numerics;
using Content.Shared._RMC14.Medical.IV;
using Content.Shared.CMU14.ThreeD;
using Content.Shared._RMC14.Inventory;
using Content.Client.Storage.Visualizers;
using Content.Shared.Stacks;
// CMU14 - original ration lid key.
using Content.Shared.Nutrition.Components;
using Content.Shared.Toggleable;
using Content.Shared.Light.Components;
using Content.Shared.Chemistry;
using Robust.Client.GameObjects;
using Robust.Client.Utility;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryPrintedMount(SpriteComponent sprite, CMU3DModelPrototype model, float yaw, out Vector2 translation)
    {
        translation = Vector2.Zero;
        if (model.ReferencePrototype is not { } source || sprite.Scale != Vector2.One ||
            sprite.Rotation != Angle.Zero || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0)
            return false;
        var flag = source.StartsWith("AU14WallFlag", StringComparison.Ordinal) || source == "RMCBannerTSE";
        var expected = flag ? Vector2.Zero : new Vector2(.5f, source.Contains("Wallmount") ? 0 :
            source.StartsWith("RMCOverheadRoadsign",StringComparison.Ordinal) ? 1 : .5f);
        if (sprite.Offset != expected)
        {
            if (source is not ("AU14WallFlagTWE" or "AU14WallFlagTWEWorn") ||
                !(sprite.Offset == new Vector2(.46875f,.875f) || sprite.Offset == new Vector2(.71875f,1.03125f) ||
                  sprite.Offset == new Vector2(1,.90625f)))
                return false;
            translation = CMU3DSpriteAppearance.RotateOffset(sprite.Offset, yaw);
        }
        var layers = 0;
        foreach (var layer in sprite.AllLayers)
        {
            if (!layer.Visible || layer.Color.A <= 0 || !layer.RsiState.IsValid && layer.Texture == null)
                continue;
            if (layer is not SpriteComponent.Layer actual || actual.ActualState?.DelayCount != 1)
                return false;
            var state = Snapshot(actual);
            if (!state.IdentityTransform || state.Color != Color.White || state.State != model.ReferenceState ||
                !CMU3DSourceReference.Matches(state.Rsi,model.ReferenceRsi))
                return false;
            layers++;
        }
        return layers == 1;
    }

    private bool TryPassengerPda(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var uid = sprite.Owner;
        if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            MetaData(uid).EntityPrototype?.ID != "PassengerPDA" ||
            !_sprites.LayerMapTryGet((uid, sprite), Content.Client.PDA.PdaVisualizerSystem.PdaVisualLayers.Base,
                out var basis, false) || basis != 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), Content.Client.PDA.PdaVisualizerSystem.PdaVisualLayers.IdLight,
                out var light, false) || light != 2 ||
            !_sprites.TryGetLayer((uid, sprite), basis, out var body, false) || !body.Visible ||
            !_sprites.TryGetLayer((uid, sprite), light, out var lamp, false))
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer.Visible && layer != body && layer != lamp)
                return false;
        }
        if (lamp.Visible)
        {
            var face = ChargerSnapshot(lamp);
            if (!face.IdentityTransform || !face.Unshaded || face.Color != Color.White ||
                face.State != "id_overlay" || face.FrameCount != 1 || face.Frame != 0 ||
                !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi))
                return false;
        }
        if (body.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
            !CMU3DSpriteAppearance.TryParts(model, Snapshot(body), sprite.Offset, sprite.Scale,
                (float)sprite.Rotation.Theta, 1, 1, false, out var full, out key))
            return false;
        if (lamp.Visible)
        {
            parts = full;
            return true;
        }
        key += ":card-removed";
        var noCard = new List<CMU3DModelPart>();
        foreach (var part in full)
        {
            if (part.Label != "ID lamp")
                noCard.Add(part);
        }
        parts = noCard;
        return true;
    }

    private bool TryEmptyApplicator(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var uid = sprite.Owner;
        if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            MetaData(uid).EntityPrototype?.ID != model.ReferencePrototype ||
            !_sprites.LayerMapTryGet((uid, sprite), Content.Shared._RMC14.Chemistry.VialVisuals.Occupied,
                out var body, false) || body != 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), Content.Shared.Chemistry.SolutionContainerLayers.Fill,
                out var fill, false) || fill != 1)
            return false;

        // Removing a vial can leave a fully transparent fill frame on the empty body.
        var index = 0;
        CMU3DButtonLayer basis = default;
        foreach (var layer in sprite.AllLayers)
        {
            var slot = index++;
            if (!layer.Visible)
            {
                if (slot <= fill)
                    return false;
                continue;
            }
            if (slot > fill || layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                actual.AnimationFrame != 0)
                return false;
            var face = Snapshot(actual);
            if (slot == fill && basis.State == "empty" && face.State == "hypospray6" &&
                face.Color.A == 0f && face.IdentityTransform &&
                CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi))
                continue;
            if (!face.IdentityTransform || face.Color != Color.White ||
                !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi) ||
                face.State != "hypospray" && (slot != body || face.State != "empty"))
                return false;
            if (slot == body)
                basis = face;
        }
        return index > fill && CMU3DSpriteAppearance.TryParts(model, basis, sprite.Offset, sprite.Scale,
            (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }

    private bool TryCrayonBox(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            MetaData(sprite.Owner).EntityPrototype?.ID != "RMCCrayonBox")
            return false;

        // ItemMapper reserves layers by name. Their ordering can vary with the appearance update.
        var index = 0;
        var visible = new HashSet<string>();
        CMU3DButtonLayer basis = default;
        foreach (var layer in sprite.AllLayers)
        {
            var slot = index++;
            if (!layer.Visible)
                continue;
            if (layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                actual.AnimationFrame != 0)
                return false;
            var face = Snapshot(actual);
            if (!face.IdentityTransform || face.Color != Color.White ||
                !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi))
                return false;
            if (slot == 0 && face.State == "crayonbox")
            {
                basis = face;
                continue;
            }

            if (face.State is not ("red" or "orange" or "yellow" or "green" or "blue" or "purple") ||
                !_sprites.LayerMapTryGet((sprite.Owner, sprite), face.State, out var mapped, false) ||
                mapped != slot || !visible.Add(face.State))
                return false;
        }
        if (!CMU3DSpriteAppearance.TryParts(model, basis, sprite.Offset, sprite.Scale,
                (float)sprite.Rotation.Theta, 1, 1, false, out var full, out key))
            return false;
        var current = new List<CMU3DModelPart>();
        foreach (var part in full)
        {
            if (part.Label.StartsWith("Carton ", StringComparison.Ordinal) || visible.Contains(part.Label))
                current.Add(part);
        }
        foreach (var color in new[] { "red", "orange", "yellow", "green", "blue", "purple" })
        {
            if (visible.Contains(color))
                key += ":" + color;
        }
        parts = current;
        return true;
    }

    private bool TrySyntheticKey(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var uid = sprite.Owner;
        var state = model.ReferenceState;
        const int basis = 0;
        if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            MetaData(uid).EntityPrototype?.ID != model.ReferencePrototype ||
            !_sprites.LayerMapTryGet((uid, sprite), ToggleableVisuals.Layer, out var light, false) || light != 1 ||
            !_sprites.TryGetLayer((uid, sprite), basis, out var body, false) || !body.Visible ||
            !_sprites.TryGetLayer((uid, sprite), light, out var overlay, false))
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer.Visible && layer != body && layer != overlay)
                return false;
        }
        foreach (var layer in new[] { body, overlay })
        {
            var face = ChargerSnapshot(layer);
            if (!face.IdentityTransform || face.Unshaded || face.Color != Color.White ||
                face.State != (layer == overlay ? state + "_on" : state) ||
                face.FrameCount != 1 || face.Frame != 0 || !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi))
                return false;
        }

        var active = Snapshot(overlay.Visible ? overlay : body) with { IdentityTransform = true };
        return CMU3DSpriteAppearance.TryParts(model, active, sprite.Offset, sprite.Scale,
            (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }

    private bool TryCandelabra(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var uid = sprite.Owner;
        if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            MetaData(uid).EntityPrototype?.ID != model.ReferencePrototype ||
            !_sprites.LayerMapTryGet((uid, sprite), "light", out var light, false) || light != 1 ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var body, false) || !body.Visible ||
            !_sprites.TryGetLayer((uid, sprite), light, out var flames, false))
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer.Visible && layer != body && layer != flames)
                return false;
        }
        foreach (var layer in new[] { body, flames })
        {
            var face = ChargerSnapshot(layer);
            if (!face.IdentityTransform || face.Unshaded || face.Color != Color.White ||
                face.State != (layer == flames ? "candelabra-on" : "candelabra") ||
                face.FrameCount != (layer == flames ? 2 : 1) || face.Frame < 0 || face.Frame >= face.FrameCount || !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi))
                return false;
        }

        var active = Snapshot(flames.Visible ? flames : body);
        return CMU3DSpriteAppearance.TryParts(model, active, sprite.Offset, sprite.Scale,
            (float)sprite.Rotation.Theta, 1, flames.Visible ? 2 : 1, false, out parts, out key);
    }

    private bool TryWorkFloodlight(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var uid = sprite.Owner;
        if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            MetaData(uid).EntityPrototype?.ID != model.ReferencePrototype ||
            !_sprites.LayerMapTryGet((uid, sprite), "base", out var basis, false) || basis != 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), "light", out var light, false) || light != 1 ||
            !_sprites.TryGetLayer((uid, sprite), basis, out var body, false) || !body.Visible ||
            !_sprites.TryGetLayer((uid, sprite), light, out var tubes, false))
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer.Visible && layer != body && layer != tubes)
                return false;
        }
        foreach (var layer in new[] { body, tubes })
        {
            var face = ChargerSnapshot(layer);
            if (!face.IdentityTransform || face.Unshaded != (layer == tubes) || face.Color != Color.White ||
                face.State != (layer == tubes ? "floodlight-on" : "floodlight") ||
                face.FrameCount != 1 || face.Frame != 0 || !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi))
                return false;
        }

        var active = Snapshot(tubes.Visible ? tubes : body) with { IdentityTransform = true };
        return CMU3DSpriteAppearance.TryParts(model, active, sprite.Offset, sprite.Scale,
            (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }

    internal bool MatchesPackedStand(SpriteComponent sprite, CMU3DModelPrototype model)
    {
        if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            sprite.NoRotation || sprite.SnapCardinals || sprite.GranularLayersRendering ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero || sprite.Offset != Vector2.Zero ||
            _sprites.GetPostShaders(sprite).Count != 0 ||
            !TryComp<IVDripComponent>(sprite.Owner, out var iv) || iv.AttachedTo != null || iv.FillPercentage != 0)
            return false;
        var index = 0;
        foreach (var layer in sprite.AllLayers)
        {
            var slot = index++;
            if (!layer.Visible)
            {
                if (slot == 1)
                    return false;
                continue;
            }
            if (slot is not (1 or 2) || layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null)
                return false;
            var face = Snapshot(actual);
            if (!face.IdentityTransform || face.Rsi == null || !CMU3DSourceReference.Matches(face.Rsi,model.ReferenceRsi) ||
                (slot == 1 ? face.State != "folded" || face.Color != Color.White : face.State != "reagent0"))
                return false;
        }
        return index >= 2;
    }

    private bool TryDroppedDialysis(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.EnableDirectionOverride || sprite.Color != Color.White ||
            MetaData(sprite.Owner).EntityPrototype?.ID != "RMCPortableDialysis" ||
            !TryComp<PortableDialysisComponent>(sprite.Owner, out var machine) ||
            machine.AttachedTo != null || machine.IsAttaching || machine.IsDetaching)
            return false;

        // GenericVisualizer reserves a second, string-keyed charge layer.
        // The original enum slot still contains the black battery0 background.
        Entity<SpriteComponent?> entity = (sprite.Owner, sprite);
        if (!_sprites.LayerMapTryGet(entity, DialysisVisualLayers.Attachment, out var attachment, false) || attachment != 1 ||
            !_sprites.LayerMapTryGet(entity, DialysisVisualLayers.Effect, out var effect, false) || effect != 2 ||
            !_sprites.LayerMapTryGet(entity, DialysisVisualLayers.Filtering, out var filter, false) || filter != 3 ||
            !_sprites.LayerMapTryGet(entity, DialysisVisualLayers.Battery, out var battery, false) || battery != 4)
            return false;
        var index = 0;
        CMU3DButtonLayer selected = default;
        foreach (var layer in sprite.AllLayers)
        {
            var slot = index++;
            if (slot is 2 or 3)
            {
                if (layer.Visible)
                    return false;
                continue;
            }
            if (slot > 5 || !layer.Visible || layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                actual.AnimationFrame != 0)
                return false;
            var face = Snapshot(actual);
            if (!face.IdentityTransform || face.Color != Color.White || face.Rsi == null ||
                !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi) ||
                slot == 0 && face.State != "portadialysis" || slot == 1 && face.State != "unhooked" ||
                slot == 4 && face.State != "battery0")
                return false;
            if (slot == 5 && (!_sprites.LayerMapTryGet(entity, "DialysisVisualLayers.Battery", out var extra, false) ||
                extra != 5 || face.State == null || !model.SpriteStates.ContainsKey(face.State)))
                return false;
            selected = face;
        }
        return index >= 5 && CMU3DSpriteAppearance.TryParts(model, selected, sprite.Offset, sprite.Scale,
            (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }

    private bool TryCeramicDisposal(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var uid = sprite.Owner;
        if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count > 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), Content.Shared.Disposal.Components.DisposalUnitVisualLayers.Base,
                out var baseIndex, false) ||
            !_sprites.LayerMapTryGet((uid, sprite), Content.Shared.Disposal.Components.DisposalUnitVisualLayers.OverlayCharging,
                out var lightIndex, false) ||
            lightIndex <= baseIndex || !_sprites.TryGetLayer((uid, sprite), baseIndex, out var body, false) ||
            !_sprites.TryGetLayer((uid, sprite), lightIndex, out var light, false) ||
            !body.Visible || !Stock(body) || light.Visible && !Stock(light))
            return false;
        foreach (var layer in sprite.AllLayers)
            if (layer.Visible && layer != body && layer != light)
                return false;
        var source = Snapshot(body);
        var pose = (source.State, light.Visible ? Snapshot(light).State : null) switch
        {
            ("disposal", "dispover-ready") => "disposal",
            ("disposal", "dispover-charge") => "disposal-red",
            ("disposal", null) when !light.Visible => "disposal-dark",
            ("disposal-charging", "dispover-ready") => "disposal-charging-green",
            ("disposal-charging", "dispover-charge") => "disposal-charging",
            ("disposal-charging", null) when !light.Visible => "disposal-charging-dark",
            ("condisposal", null) when !light.Visible => "condisposal",
            _ => null,
        };
        return pose != null && CMU3DSpriteAppearance.TryParts(model, source with { State = pose },
            sprite.Offset, sprite.Scale, (float)sprite.Rotation.Theta, 4, 1, false, out parts, out key);

        bool Stock(SpriteComponent.Layer layer) =>
            layer.ActualState is { RsiDirections: RsiDirectionType.Dir4, DelayCount: 1 } &&
            layer.AnimationFrame == 0 && layer.Color == Color.White && layer.Texture == null &&
            layer.Shader == null && layer.ShaderPrototype == null && layer.CopyToShaderParameters == null &&
            layer.DirOffset == SpriteComponent.DirectionOffset.None && Snapshot(layer).IdentityTransform &&
            CMU3DSourceReference.Matches(Snapshot(layer).Rsi, model.ReferenceRsi);
    }

    private bool TryLoosePowerCell(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var uid = sprite.Owner;
        if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            !_sprites.LayerMapTryGet((uid, sprite), Content.Client.PowerCell.PowerCellVisualLayers.Base, out var baseIndex, false) ||
            !_sprites.LayerMapTryGet((uid, sprite), Content.Client.PowerCell.PowerCellVisualLayers.Unshaded, out var ledIndex, false) ||
            ledIndex <= baseIndex || !_sprites.TryGetLayer((uid, sprite), baseIndex, out var body, false) ||
            !_sprites.TryGetLayer((uid, sprite), ledIndex, out var led, false) ||
            !led.Visible || led.State.Name != "o2" || led.ShaderPrototype != "unshaded" ||
            led.Color != Color.White || led.Offset != Vector2.Zero || led.Scale != Vector2.One ||
            led.Rotation != Angle.Zero || led.Texture != null || led.AnimationFrame != 0 ||
            led.DirOffset != SpriteComponent.DirectionOffset.None || body.DirOffset != SpriteComponent.DirectionOffset.None ||
            led.CopyToShaderParameters != null || body.CopyToShaderParameters != null ||
            led.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
            body.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
            !CMU3DSourceReference.Matches(Snapshot(led).Rsi, model.ReferenceRsi))
            return false;
        foreach (var layer in sprite.AllLayers)
            if (layer.Visible && layer != body && layer != led)
                return false;
        return CMU3DSpriteAppearance.TryParts(model, Snapshot(body), sprite.Offset, sprite.Scale,
            (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }

    internal bool TrySpriteParts(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key, bool placedMaterialOffset = false)
    {
        parts = [];
        key = string.Empty;
        var opening = model.FloorOpening != null || model.CeilingOpening != null;
        if (!CMU3DSpriteAppearance.SupportsRotation(model, sprite.NoRotation, sprite.SnapCardinals,
                model.SourceSpriteRotates && (sprite.GranularLayersRendering ||
                                               _sprites.GetPostShaders(sprite).Count > 0)))
            return false;
        if (opening && (sprite.NoRotation != model.SourcePinnedFacing || sprite.SnapCardinals || sprite.Color != Color.White ||
                        sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count > 0 ||
                        model.SourceDirections != 1 || model.SpriteStates.Count != 1))
            return false;
        // CMU14 - the unkeyed shell remains visible beneath the generic visualizer.
        if (model.ID.StartsWith("CMU3DMapRation", StringComparison.Ordinal))
        {
            Entity<SpriteComponent?> ration = (sprite.Owner, sprite);
            if (MetaData(sprite.Owner).EntityPrototype?.ID != model.ReferencePrototype ||
                !sprite.Visible || sprite.EnableDirectionOverride || sprite.Color != Color.White ||
                !_sprites.TryGetLayer(ration, 0, out var shellLayer, false) ||
                !OriginalRationLayer(shellLayer) || shellLayer.State.Name != "closed" ||
                !_sprites.LayerMapTryGet(ration, OpenableVisuals.Layer, out var lidIndex, false) ||
                lidIndex <= 0 || !_sprites.TryGetLayer(ration, lidIndex, out var lidLayer, false) ||
                !OriginalRationLayer(lidLayer) || lidLayer.State.Name is not ("open" or "closed"))
                return false;

            foreach (var extraLayer in sprite.AllLayers)
                if (extraLayer.Visible && extraLayer != shellLayer && extraLayer != lidLayer)
                    return false;

            return CMU3DSpriteAppearance.TryParts(model, Snapshot(lidLayer), sprite.Offset, sprite.Scale,
                (float) sprite.Rotation.Theta, 1, 1, false, out parts, out key);

            bool OriginalRationLayer(SpriteComponent.Layer original) =>
                original.Visible && original.Color == Color.White && Snapshot(original).IdentityTransform &&
                original.ActualState is { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } &&
                original.CopyToShaderParameters == null && original.DirOffset == SpriteComponent.DirectionOffset.None &&
                CMU3DSourceReference.Matches(Snapshot(original).Rsi, model.ReferenceRsi);
        }
        // CMU14 - resolve only stock ground layers. Extra attachments require their own geometry.
        if (model.ID.StartsWith("CMU3DMapSidearm", StringComparison.Ordinal))
        {
            Entity<SpriteComponent?> sidearm = (sprite.Owner, sprite);
            if (MetaData(sprite.Owner).EntityPrototype?.ID != model.ReferencePrototype ||
                !sprite.Visible || sprite.EnableDirectionOverride || sprite.Color != Color.White ||
                !_sprites.TryGetLayer(sidearm, 0, out var sidearmBase, false) ||
                !sidearmBase.Visible || !OriginalSidearmLayer(sidearmBase) ||
                sidearmBase.State.Name is not ("base" or "bolt-open"))
                return false;

            var sidearmPose = sidearmBase.State.Name;
            if (model.SpriteStates.ContainsKey("icon"))
            {
                if (!_sprites.TryGetLayer(sidearm, 1, out var sidearmMag, false) ||
                    sidearmMag.State.Name != "mag-0" || !OriginalSidearmLayer(sidearmMag))
                    return false;

                foreach (var extraLayer in sprite.AllLayers)
                    if (extraLayer.Visible && extraLayer != sidearmBase && extraLayer != sidearmMag)
                        return false;

                if (sidearmMag.Visible)
                    sidearmPose = sidearmPose == "bolt-open" ? "mag-0" : "icon";
            }
            else
            {
                foreach (var extraLayer in sprite.AllLayers)
                    if (extraLayer.Visible && extraLayer != sidearmBase)
                        return false;
            }

            var sidearmView = Snapshot(sidearmBase) with { State = sidearmPose };
            return CMU3DSpriteAppearance.TryParts(model, sidearmView, sprite.Offset, sprite.Scale,
                (float) sprite.Rotation.Theta, 1, 1, false, out parts, out key);

            bool OriginalSidearmLayer(SpriteComponent.Layer stock) =>
                stock.ActualState is { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } &&
                stock.Color == Color.White && Snapshot(stock).IdentityTransform &&
                stock.CopyToShaderParameters == null && stock.DirOffset == SpriteComponent.DirectionOffset.None &&
                CMU3DSourceReference.Matches(Snapshot(stock).Rsi, model.ReferenceRsi);
        }
        // CMU14 - read the final appearance after storage and weld visualization.
        if (model.ID == "CMU3DMapWallFireLocker")
        {
            Entity<SpriteComponent?> fireLocker = (sprite.Owner, sprite);
            if (MetaData(sprite.Owner).EntityPrototype?.ID != "ClosetWallFire" ||
                !sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
                !_sprites.TryGetLayer(fireLocker, 0, out var fireShell, false) ||
                !_sprites.TryGetLayer(fireLocker, 1, out var fireLeaf, false) ||
                !_sprites.TryGetLayer(fireLocker, 2, out var fireSeam, false) ||
                !fireShell.Visible || !fireLeaf.Visible || fireShell.State.Name != "fire" ||
                fireLeaf.State.Name is not ("fire_open" or "fire_door") || fireSeam.State.Name != "welded" ||
                fireSeam.Visible && fireLeaf.State.Name != "fire_door")
                return false;

            foreach (var fireCandidate in sprite.AllLayers)
            {
                if (!fireCandidate.Visible)
                    continue;
                if (fireCandidate is not SpriteComponent.Layer fireLayer ||
                    (fireLayer != fireShell && fireLayer != fireLeaf && fireLayer != fireSeam) ||
                    fireLayer.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                    fireLayer.Color != Color.White || !Snapshot(fireLayer).IdentityTransform ||
                    fireLayer.CopyToShaderParameters != null || fireLayer.DirOffset != SpriteComponent.DirectionOffset.None ||
                    !CMU3DSourceReference.Matches(Snapshot(fireLayer).Rsi, model.ReferenceRsi))
                    return false;
            }

            return CMU3DSpriteAppearance.TryParts(model, Snapshot(fireSeam.Visible ? fireSeam : fireLeaf), sprite.Offset,
                sprite.Scale, (float) sprite.Rotation.Theta, 1, 1, false, out parts, out key);
        }
        if (model.ID == "CMU3DLooseWeaponNailgun")
        {
            Entity<SpriteComponent?> nailgun = (sprite.Owner, sprite);
            if (MetaData(sprite.Owner).EntityPrototype?.ID != model.ReferencePrototype ||
                !sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
                !_sprites.TryGetLayer(nailgun, 0, out var nailBody, false) ||
                !_sprites.TryGetLayer(nailgun, 1, out var nailMag, false) ||
                !nailBody.Visible || !OriginalNailLayer(nailBody, "base") || !OriginalNailLayer(nailMag, "mag-0"))
                return false;

            foreach (var entry in sprite.AllLayers)
                if (entry.Visible && entry != nailBody && entry != nailMag)
                    return false;

            // The icon is the verified composite of the body and the single magazine step.
            var composite = Snapshot(nailBody) with { State = nailMag.Visible ? "icon" : "base" };
            return CMU3DSpriteAppearance.TryParts(model, composite, sprite.Offset, sprite.Scale,
                (float) sprite.Rotation.Theta, 1, 1, false, out parts, out key);

            bool OriginalNailLayer(SpriteComponent.Layer layer, string state) =>
                layer.State.Name == state &&
                layer.ActualState is { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } &&
                layer.Color == Color.White && Snapshot(layer).IdentityTransform &&
                layer.CopyToShaderParameters == null && layer.DirOffset == SpriteComponent.DirectionOffset.None &&
                CMU3DSourceReference.Matches(Snapshot(layer).Rsi, model.ReferenceRsi);
        }
        if (model.ID.StartsWith("CMU3DMapModular", StringComparison.Ordinal))
            return TryModularSupply(sprite, model, out parts, out key);
        if (model.ID.StartsWith("CMU3DMapMagazine", StringComparison.Ordinal))
        {
            Entity<SpriteComponent?> magazine = (sprite.Owner, sprite);
            var speedloader = model.ID is "CMU3DMapMagazineSpeedloader357" or "CMU3DMapMagazineSpeedloaderM44";
            if (model.ReferenceState is not { } magazineIndicator || model.SpriteStates.Count != (speedloader ? 6 : 2) ||
                !model.SpriteStates.ContainsKey(magazineIndicator))
                return false;
            var magazineShellState = model.SpriteStates.ContainsKey("base_ap") ? "base_ap" :
                model.SpriteStates.ContainsKey("mag-0") ? "mag-0" : "base";
            if (MetaData(sprite.Owner).EntityPrototype?.ID != model.ReferencePrototype ||
                !sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
                !_sprites.TryGetLayer(magazine, 0, out var magazineBody, false) ||
                !_sprites.TryGetLayer(magazine, 1, out var magazineLoad, false) ||
                !magazineBody.Visible || !StockLayer(magazineBody, magazineShellState))
                return false;

            if (speedloader)
            {
                // A hidden overlay can retain any of the five previous steps.
                if (magazineLoad.State.Name is not ("base-1" or "base-2" or "base-3" or "base-4" or "base-5"))
                    return false;

                magazineIndicator = magazineLoad.State.Name;
            }

            if (!StockLayer(magazineLoad, magazineIndicator))
                return false;
            foreach (var layer in sprite.AllLayers)
                if (layer.Visible && layer != magazineBody && layer != magazineLoad)
                    return false;

            // MagazineVisuals owns the overlay. Follow its visibility without inferring ammo counts.
            return CMU3DSpriteAppearance.TryParts(model, Snapshot(magazineLoad.Visible ? magazineLoad : magazineBody),
                sprite.Offset, sprite.Scale, (float) sprite.Rotation.Theta, 1, 1, false, out parts, out key);

            bool StockLayer(SpriteComponent.Layer layer, string state) =>
                layer.State.Name == state &&
                layer.ActualState is { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } &&
                layer.Color == Color.White && Snapshot(layer).IdentityTransform &&
                CMU3DSourceReference.Matches(Snapshot(layer).Rsi, model.ReferenceRsi);
        }
        if (model.ID.StartsWith("CMU3DBenchEndBenchComfy", StringComparison.Ordinal))
        {
            Entity<SpriteComponent?> bench = (sprite.Owner, sprite);
            if (!sprite.Visible || !sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
                sprite.Color != Color.White || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
                !_sprites.TryGetLayer(bench, 0, out var frameLayer, false) ||
                !_sprites.TryGetLayer(bench, 1, out var cushion, false) ||
                frameLayer.State.Name != "bench_solo_base" || cushion.State.Name != "bench_solo_cover" ||
                frameLayer.Color != Color.FromHex("#767e82") || cushion.Color != Color.White ||
                !BenchLayer(frameLayer) || !BenchLayer(cushion))
                return false;
            foreach (var extra in sprite.AllLayers)
                if (extra.Visible && extra != frameLayer && extra != cushion)
                    return false;

            // The frame tint is already applied in linear space to the metal only.
            return CMU3DSpriteAppearance.TryParts(model, Snapshot(frameLayer) with { Color = Color.White },
                sprite.Offset, sprite.Scale, (float)sprite.Rotation.Theta, 4, 1, false, out parts, out key);

            bool BenchLayer(SpriteComponent.Layer layer) =>
                layer.Visible && layer.ActualState is { RsiDirections: RsiDirectionType.Dir4, DelayCount: 1 } &&
                layer.AnimationFrame == 0 && layer.Shader == null && layer.ShaderPrototype == null &&
                layer.Texture == null && layer.CopyToShaderParameters == null &&
                layer.DirOffset == SpriteComponent.DirectionOffset.None && Snapshot(layer).IdentityTransform &&
                CMU3DSourceReference.Matches(Snapshot(layer).Rsi, model.ReferenceRsi);
        }
        // CMU14 - follow the exercise visualizer.
        if (model.ID == "CMU3DShipGymLifter")
        {
            Entity<SpriteComponent?> lifter = (sprite.Owner, sprite);
            if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
                sprite.SnapCardinals || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
                !_sprites.LayerMapTryGet(lifter, Content.Shared.CMU14.Gym.CMUExerciseMachineVisuals.InUse,
                    out var exerciseIndex, false) || exerciseIndex != 0 ||
                !_sprites.TryGetLayer(lifter, exerciseIndex, out var exercise, false) ||
                exercise.State.Name is not ("fitnesslifter" or "fitnesslifter2") ||
                exercise.ActualState is not { RsiDirections: RsiDirectionType.Dir1 } exerciseState ||
                exercise.DirOffset != SpriteComponent.DirectionOffset.None || exercise.CopyToShaderParameters != null)
                return false;
            foreach (var extra in sprite.AllLayers)
                if (extra.Visible && extra != exercise)
                    return false;
            // SyncMachine owns the animation clock. Only the resting arms are
            // stored under a separate key, cut from the same idle RSI frame.
            var active = Snapshot(exercise);
            if (active.State == "fitnesslifter")
                active = active with { State = "fitnesslifter_rest" };
            if (!CMU3DSpriteAppearance.TryParts(model, active, sprite.Offset, sprite.Scale,
                    (float)sprite.Rotation.Theta, 1, exerciseState.DelayCount, false, out var movingParts, out _))
                return false;
            parts = [..model.Parts, ..movingParts];
            key = $"{exercise.State.Name}:{exercise.AnimationFrame}";
            return true;
        }
        if (model.ID == "CMU3DMapCorkBoard")
        {
            Entity<SpriteComponent?> board = (sprite.Owner, sprite);
            if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
                !_sprites.LayerMapTryGet(board, Content.Shared.Storage.Components.StorageFillLayers.Fill, out var paperIndex, false) ||
                paperIndex != 1 || !_sprites.TryGetLayer(board, 0, out var cork, false) ||
                !_sprites.TryGetLayer(board, paperIndex, out var notices, false) ||
                !cork.Visible || cork.State.Name != "noticeboard" || !OriginalBoard(cork) ||
                notices.Visible && (notices.State.Name != "notice-0" || !OriginalBoard(notices)))
                return false;
            foreach (var extra in sprite.AllLayers)
                if (extra.Visible && extra != cork && extra != notices)
                    return false;
            // The Bosenmori wall selection consumes the saved 30-pixel offset.
            var boardOffset = sprite.Offset == new Vector2(0, .9375f) ? Vector2.Zero : sprite.Offset;
            return CMU3DSpriteAppearance.TryParts(model, Snapshot(cork), boardOffset, sprite.Scale,
                (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);

            bool OriginalBoard(SpriteComponent.Layer layer) =>
                layer.Color == Color.White && layer.ActualState is { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } &&
                layer.AnimationFrame == 0 && layer.Shader == null && layer.ShaderPrototype == null &&
                layer.Texture == null && layer.CopyToShaderParameters == null &&
                layer.DirOffset == SpriteComponent.DirectionOffset.None && Snapshot(layer).IdentityTransform &&
                CMU3DSourceReference.Matches(Snapshot(layer).Rsi, model.ReferenceRsi);
        }
        if (model.ID is "CMU3DMapHeadwearRMCPowerCellAPC" or "CMU3DMapHeadwearRMCPowerCellHyperEmpty")
            return TryLoosePowerCell(sprite, model, out parts, out key);
        if (model.ID.StartsWith("CMU3DBlueHullTube", StringComparison.Ordinal))
        {
            if (sprite.EnableDirectionOverride || sprite.SnapCardinals || sprite.Color != Color.White ||
                sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count > 0)
                return false;

            SpriteComponent.Layer? housing = null;
            SpriteComponent.Layer? tube = null;
            foreach (var entry in sprite.AllLayers)
            {
                if (tube != null || entry is not SpriteComponent.Layer lampLayer ||
                    lampLayer.State.Name != (housing == null ? "btube-empty" : "btube1") ||
                    lampLayer.ActualState is not { RsiDirections: RsiDirectionType.Dir4, DelayCount: 1 } ||
                    lampLayer.AnimationFrame != 0 || lampLayer.Texture != null || lampLayer.Color != Color.White ||
                    lampLayer.Offset != Vector2.Zero || lampLayer.Rotation != Angle.Zero || lampLayer.Scale != Vector2.One ||
                    lampLayer.DirOffset != SpriteComponent.DirectionOffset.None || lampLayer.CopyToShaderParameters != null ||
                    lampLayer.Shader != null || lampLayer.ShaderPrototype != null ||
                    !CMU3DSourceReference.Matches(Snapshot(lampLayer).Rsi, model.ReferenceRsi))
                    return false;

                if (housing == null)
                    housing = lampLayer;
                else
                    tube = lampLayer;
            }

            return housing is { Visible: true } && tube != null &&
                CMU3DSpriteAppearance.TryParts(model, Snapshot(tube.Visible ? tube : housing), sprite.Offset,
                    sprite.Scale, (float)sprite.Rotation.Theta, 4, 1, false, out parts, out key);
        }
        if (model.ID == "CMU3DMapProduceProcessor")
        {
            if (sprite.EnableDirectionOverride || sprite.Color != Color.White)
                return false;
            var processorIndex = 0;
            SpriteComponent.Layer? processorBasis = null;
            foreach (var processorEntry in sprite.AllLayers)
            {
                var processorState = processorIndex switch { 0 => "icon", 1 => "unlit", 2 => "inserting", 3 => "panel", _ => null };
                if (processorState == null || processorEntry is not SpriteComponent.Layer processorLayer || !processorLayer.Visible ||
                    processorLayer.State.Name != processorState || processorLayer.AnimationFrame != 0 || processorLayer.Color != Color.White ||
                    processorLayer.Scale != Vector2.One || processorLayer.Offset != Vector2.Zero || processorLayer.Rotation != Angle.Zero ||
                    processorLayer.Texture != null || processorLayer.CopyToShaderParameters != null ||
                    processorLayer.DirOffset != SpriteComponent.DirectionOffset.None ||
                    processorLayer.ActualState?.RsiDirections != (processorIndex == 2 ? RsiDirectionType.Dir4 : RsiDirectionType.Dir1) ||
                    !CMU3DSourceReference.Matches(Snapshot(processorLayer).Rsi, model.ReferenceRsi) ||
                    (processorIndex == 1 ? processorLayer.ShaderPrototype != "unshaded" : processorLayer.Shader != null || processorLayer.ShaderPrototype != null))
                    return false;
                processorBasis ??= processorLayer;
                processorIndex++;
            }
            return processorIndex == 4 && processorBasis != null && CMU3DSpriteAppearance.TryParts(model, Snapshot(processorBasis),
                sprite.Offset, sprite.Scale, (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
        }
        if (model.ID == "CMU3DMapDialysis")
            return TryDroppedDialysis(sprite, model, out parts, out key);
        if (model.ID.StartsWith("CMU3DMapCeramic", StringComparison.Ordinal))
            return TryCeramicDisposal(sprite, model, out parts, out key);
        if (model.ID == "CMU3DShipMopCart")
            return TryMopCart(sprite, model, out parts, out key);
        if (model.ID.StartsWith("CMU3DShipBasin", StringComparison.Ordinal))
            return TryBasin(sprite, model, out parts, out key);
        if (model.ID == "CMU3DShipSmartFridge")
            return TrySmartFridge(sprite, model, out parts, out key);
        if (model.ID.StartsWith("CMU3DShipAirAlarm", StringComparison.Ordinal))
            return TryAirAlarmLayers(sprite, model, out parts, out key);
        if (model.ID == "CMU3DShipPortableGenerator")
            return TryPortableGenerator(sprite, model, out parts, out key);
        if (model.ID == "CMU3DShipMicrowave")
            return TryMicrowave(sprite, model, out parts, out key);
        if (model.ID == "CMU3DShipCellCharger")
            return TryCellCharger(sprite, model, out parts, out key);
        if (model.ID.StartsWith("CMU3DMapOfficePaper", StringComparison.Ordinal) && model.ReferencePrototype != "CMUGalaxyMap")
            return TryOfficePaper(sprite, model, out parts, out key);
        if (model.ID.StartsWith("CMU3DMapLetterhead", StringComparison.Ordinal))
            return TryLetterhead(sprite, model, out parts, out key);
        if (model.ID.StartsWith("CMU3DMapPrintedBook", StringComparison.Ordinal))
            return TryPrintedBook(sprite, model, out parts, out key);
        if (model.ID.StartsWith("CMU3DMapStationFood", StringComparison.Ordinal) &&
            model.ReferencePrototype is "FoodSoupStew" or "FoodSoupTomato" or "FoodSoupMiso" or "FoodSaladCaesar" or
                "FoodMeatBearCutletCooked" or "EggBoxBroken" or "FoodKebabSkewer")
            return TryStationFood(sprite, model, out parts, out key);
        if (model.ID is "CMU3DMapDrinkStockRMCBeerPack" or "CMU3DMapEngineeringStockRMCEngineerKit" ||
            model.ID.StartsWith("CMU3DMapPocket", StringComparison.Ordinal))
            return TryPocketPack(sprite, model, placedMaterialOffset, out parts, out key);
        if (model.ID.StartsWith("CMU3DMapStockApc", StringComparison.Ordinal))
            return TryStockApc(sprite, model, out parts, out key);
        if (model.ID == "CMU3DMapSmallGoodsPassengerPDA")
            return TryPassengerPda(sprite, model, out parts, out key);
        if (model.ID is "CMU3DMapSmallGoodsCMHypospray" or "CMU3DMapSmallGoodsCMHyposprayWithVial")
            return TryEmptyApplicator(sprite, model, out parts, out key);
        if (model.ID == "CMU3DMapSmallGoodsCrayonBox")
            return TryCrayonBox(sprite, model, out parts, out key);
        if (model.ID is "CMU3DMapTravelKitRMCSynthResetKey" or "CMU3DMapTravelKitRMCSynthResetKeySeegson")
            return TrySyntheticKey(sprite, model, out parts, out key);
        if (model.ID == "CMU3DMapCandelabra")
            return TryCandelabra(sprite, model, out parts, out key);
        if (model.ID == "CMU3DMapWorkFloodlight")
            return TryWorkFloodlight(sprite, model, out parts, out key);
        if (model.ID is "CMU3DMapRMCLighter" or "CMU3DMapRMCZippo" or "CMU3DMapRMCZippoGold")
            return TryPocketLighter(sprite, model, out parts, out key);
        if (model.ID is "CMU3DMapCandleInfinite" or "CMU3DMapCandleBlackInfinite" or
            "CMU3DMapCandleBlueInfinite" or "CMU3DMapCandleBlueSmallInfinite")
            return TryDecorativeCandle(sprite, model, out parts, out key);
        if (model.ID == "CMU3DBushGravityGenerator")
            return TryGravityDisplay(sprite, model, out parts, out key);
        if (model.ID == "CMU3DShipBrigTimer")
            return TryBrigDisplay(sprite, model, out parts, out key);
        if (model.ID is "CMU3DMapDropCMFlare" or "CMU3DMapDropRuMCFlareWhite" or "CMU3DMapDropRMCFlareCAS")
            return TryDroppedLight(sprite, model, out parts, out key);
        SpriteComponent.Layer? basis = null;
        SpriteComponent.Layer? maskRubber = null;
        string? maskState = null;
        if (model.ID == "CMU3DMapMarineGasMask")
        {
            Entity<SpriteComponent?> mask = (sprite.Owner, sprite);
            if (!_sprites.LayerMapTryGet(mask, Content.Shared._RMC14.Item.ItemCamouflageLayers.Layer, out var index, false) ||
                index != 1 || !_sprites.TryGetLayer(mask, index, out maskRubber, false) ||
                !_sprites.TryGetLayer(mask, 0, out var body, false) || !body.Visible || body.State.Name != "base" ||
                !maskRubber.Visible || maskRubber.Color.A != 1 || maskRubber.State.Name != "camo" ||
                maskRubber.ActualState?.DelayCount != 1 || maskRubber.ActualState.RsiDirections != RsiDirectionType.Dir1 ||
                maskRubber.CopyToShaderParameters != null || maskRubber.DirOffset != SpriteComponent.DirectionOffset.None ||
                !Snapshot(maskRubber).IdentityTransform || !CMU3DSourceReference.Matches(Snapshot(maskRubber).Rsi, model.ReferenceRsi))
                return false;
            if (maskRubber.Color != Color.White)
            {
                maskState = model.ID + maskRubber.Color.ToHexNoAlpha().TrimStart('#').ToUpperInvariant();
                if (!_prototypes.TryIndex<CMU3DModelPrototype>(maskState, out var tinted) || tinted.ReferenceRsi != model.ReferenceRsi)
                    return false;
                model = tinted;
            }
        }
        SpriteComponent.Layer? coveredTray = null;
        if (model.ID == "CMU3DPaperBin")
        {
            Entity<SpriteComponent?> tray = (sprite.Owner, sprite);
            if (sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
                !_sprites.TryGetLayer(tray, 0, out var body, false) || !body.Visible ||
                body.State.Name != "paper_bin0" || !OriginalTrayLayer(body))
                return false;
            if (_sprites.LayerMapTryGet(tray, "paper_bin1", out var index, false))
            {
                if (index <= 0 || !_sprites.TryGetLayer(tray, index, out var paper, false) ||
                    paper.State.Name != "paper_bin1" || !OriginalTrayLayer(paper))
                    return false;
                if (paper.Visible)
                    coveredTray = body;
            }
            bool OriginalTrayLayer(SpriteComponent.Layer layer) =>
                layer.Color == Color.White && layer.Texture == null && layer.Shader == null &&
                layer.ShaderPrototype == null && layer.CopyToShaderParameters == null &&
                layer.DirOffset == SpriteComponent.DirectionOffset.None && Snapshot(layer).IdentityTransform &&
                CMU3DSourceReference.Matches(Snapshot(layer).Rsi, model.ReferenceRsi);
        }
        SpriteComponent.Layer? coveredMedical = null;
        if (model.ID is "CMU3DHunterIVStand" or "CMU3DHunterCryoCell")
        {
            Entity<SpriteComponent?> equipment = (sprite.Owner, sprite);
            if (!_sprites.TryGetLayer(equipment, 0, out var housing, false) || !housing.Visible ||
                !_sprites.TryGetLayer(equipment, 1, out var overlay, false))
                return false;
            if (model.ID == "CMU3DHunterIVStand")
            {
                if (overlay.Visible && (overlay.State.Name != "reagent0" || overlay.Texture != null ||
                    overlay.Shader != null || overlay.ShaderPrototype != null ||
                    !CMU3DSourceReference.Matches(Snapshot(overlay).Rsi, model.ReferenceRsi)))
                    return false;
                coveredMedical = overlay;
            }
            else if (overlay.Visible)
            {
                if ((housing.State.Name, overlay.State.Name) is not
                        (("pred_cell-on-empty", "pred_cell-on-occupied") or ("pred_cell-off-empty", "pred_cell-off-occupied")) ||
                    housing.Texture != null || housing.Shader != null || housing.ShaderPrototype != null ||
                    housing.Color != Color.White || !Snapshot(housing).IdentityTransform ||
                    !CMU3DSourceReference.Matches(Snapshot(housing).Rsi, model.ReferenceRsi))
                    return false;
                coveredMedical = housing;
            }
            else if (housing.State.Name != "pred_cell")
                return false;
        }
        SpriteComponent.Layer? blankLock = null;
        SpriteComponent.Layer? weldOverlay = null;
        if (model.ID == "CMU3DShipSuitStorage")
        {
            Entity<SpriteComponent?> locker = (sprite.Owner, sprite);
            if (!sprite.NoRotation || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
                !_sprites.TryGetLayer(locker, 0, out var suitBody, false) || !suitBody.Visible ||
                suitBody.State.Name is not ("closed" or "open") ||
                !_sprites.TryGetLayer(locker, 1, out var weld, false) ||
                !_sprites.TryGetLayer(locker, 2, out var lamp, false))
                return false;
            // Both source lock states have zero alpha over their entire extent.
            if (lamp.Visible && (lamp.State.Name is not ("locked" or "unlocked") || lamp.Texture != null ||
                lamp.ShaderPrototype != "unshaded" || !CMU3DSourceReference.Matches(Snapshot(lamp).Rsi, model.ReferenceRsi)))
                return false;
            blankLock = lamp;
            if (weld.Visible)
            {
                if (suitBody.State.Name != "closed" || weld.State.Name != "welded" || weld.Color != Color.White ||
                    weld.Texture != null || weld.Shader != null || weld.ShaderPrototype != null ||
                    !Snapshot(weld).IdentityTransform || !CMU3DSourceReference.Matches(Snapshot(weld).Rsi, model.ReferenceRsi))
                    return false;
                weldOverlay = weld;
            }
        }
        SpriteComponent.Layer? coveredRack = null;
        if (model.ID == "CMU3DShipMugRack")
        {
            Entity<SpriteComponent?> rack = (sprite.Owner, sprite);
            if (!_sprites.TryGetLayer(rack, 0, out var body, false) || !body.Visible ||
                body.State.Name != "mug-rack" || body.Color != Color.White || body.Texture != null ||
                body.Shader != null || body.ShaderPrototype != null || !Snapshot(body).IdentityTransform ||
                !CMU3DSourceReference.Matches(Snapshot(body).Rsi, model.ReferenceRsi) ||
                !_sprites.LayerMapTryGet(rack, Content.Shared.CMU14.Kitchen.CMUMugRackVisuals.Fill,
                    out var index, false) || index != 1 || !_sprites.TryGetLayer(rack, index, out var mugs, false) ||
                mugs.Visible && mugs.State.Name is not ("mugs-1" or "mugs-2" or "mugs-3"))
                return false;
            if (mugs.Visible)
                coveredRack = body;
        }
        SpriteComponent.Layer? coveredBookcase = null;
        if (model.ID is "CMU3DHunterBookcase" or "CMU3DHunterBookcaseRaisedDeck")
        {
            Entity<SpriteComponent?> shelf = (sprite.Owner, sprite);
            if (sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
                !_sprites.TryGetLayer(shelf, 0, out var emptyShelf, false) || !emptyShelf.Visible ||
                emptyShelf.State.Name != "book-0" || emptyShelf.Color != Color.White || emptyShelf.Texture != null ||
                emptyShelf.Shader != null || emptyShelf.ShaderPrototype != null || !Snapshot(emptyShelf).IdentityTransform ||
                !CMU3DSourceReference.Matches(Snapshot(emptyShelf).Rsi, model.ReferenceRsi) ||
                !_sprites.LayerMapTryGet(shelf, Content.Shared.Storage.Components.StorageFillLayers.Fill, out var index, false) ||
                index != 1 || !_sprites.TryGetLayer(shelf, index, out var books, false) || !books.Visible ||
                books.State.Name is not ("book-0" or "book-1" or "book-2" or "book-3" or "book-4"))
                return false;
            coveredBookcase = emptyShelf;
        }
        SpriteComponent.Layer? coveredDrawer = null;
        // CMU14 - unpowered registers and hand weights.
        if (model.ID.StartsWith("CMU3DMapTill", StringComparison.Ordinal) ||
            model.ID is "CMU3DFilingCabinet" or "CMU3DMapWoodFilingChest" or "CMU3DMapTallWoodFilingCabinet")
        {
            Entity<SpriteComponent?> cabinet = (sprite.Owner, sprite);
            if (!_sprites.LayerMapTryGet(cabinet, "openLayer", out var index, false) || index != 1 ||
                !_sprites.TryGetLayer(cabinet, 0, out var body, false) ||
                !_sprites.TryGetLayer(cabinet, index, out var drawer, false) ||
                !body.Visible || body.State.Name != model.ReferenceState || drawer.State.Name != model.ReferenceState + "-open" ||
                !OrdinaryDrawerLayer(body) || drawer.Visible && !OrdinaryDrawerLayer(drawer))
                return false;
            // The open frame is opaque at every painted base pixel.
            if (drawer.Visible)
                coveredDrawer = body;

            bool OrdinaryDrawerLayer(SpriteComponent.Layer layer) =>
                layer.Color == Color.White && layer.Shader == null && layer.ShaderPrototype == null &&
                layer.Texture == null && layer.CopyToShaderParameters == null &&
                layer.DirOffset == SpriteComponent.DirectionOffset.None && Snapshot(layer).IdentityTransform &&
                CMU3DSourceReference.Matches(Snapshot(layer).Rsi, model.ReferenceRsi);
        }
        SpriteComponent.Layer? pizzaBase = null;
        if (model.ID is "CMU3DMapRMCBoxPizza" or "CMU3DMapRMCBoxPizzaGalaxy")
        {
            Entity<SpriteComponent?> carton = (sprite.Owner,sprite);
            if (!_sprites.LayerMapTryGet(carton, StorageVisualLayers.Base, out var baseSlot, false) ||
                !_sprites.LayerMapTryGet(carton, StorageVisualLayers.Door, out var doorSlot, false) ||
                baseSlot >= doorSlot || !_sprites.TryGetLayer(carton,baseSlot,out pizzaBase,false) ||
                !_sprites.TryGetLayer(carton,doorSlot,out var door,false) ||
                !pizzaBase.Visible || !door.Visible || pizzaBase.State.Name != "pizzabox1" ||
                door.State.Name is not ("pizzabox1" or "pizzabox_open") || pizzaBase.CopyToShaderParameters != null ||
                pizzaBase.DirOffset != SpriteComponent.DirectionOffset.None || !Snapshot(pizzaBase).IdentityTransform ||
                pizzaBase.Color != Color.White || !CMU3DSourceReference.Matches(Snapshot(pizzaBase).Rsi,model.ReferenceRsi))
                return false;
        }
        SpriteComponent.Layer? coveredPipe = null;
        if (model.ID == "CMU3DHunterOxygenPort")
        {
            // The north plate covers all 49 painted pipe pixels, even above exposed plating.
            if (!_sprites.TryGetLayer((sprite.Owner, sprite), 0, out var pipe, false) ||
                !_sprites.TryGetLayer((sprite.Owner, sprite), 1, out var plate, false) ||
                !plate.Visible || plate.State.Name != "map_connector" ||
                pipe.State.Name != "pipeUnaryConnectors" || !Snapshot(pipe).IdentityTransform ||
                pipe.DirOffset != SpriteComponent.DirectionOffset.None || pipe.CopyToShaderParameters != null ||
                pipe.ActualState is not { RsiDirections: RsiDirectionType.Dir4, DelayCount: 1 } ||
                !CMU3DSourceReference.Matches(Snapshot(pipe).Rsi, "Structures/Piping/Atmospherics/pipe.rsi"))
                return false;
            coveredPipe = pipe;
        }
        var mixer = model.ID is "CMU3DShipMedbayDispenser" or "CMU3DShipIndustrialMixer" or
            "CMU3DShipLabStim" or "CMU3DShipLabDispenser";
        var aiCabinet = model.ID is "CMU3DShipAresCabinet" or "CMU3DShipApolloCabinet";
        SpriteComponent.Layer? displayCase = null;
        if (aiCabinet || mixer || model.ID.StartsWith("CMU3DShipVideoBank", StringComparison.Ordinal) ||
            model.ID is "CMU3DShipWoodTelevision" or "CMU3DShipWallTelevision")
        {
            Entity<SpriteComponent?> ownerDisplay = (sprite.Owner, sprite);
            var bank = model.ReferenceState == "multimonitormedium_off";
            var hasPanel = aiCabinet || bank || mixer
                ? _sprites.LayerMapTryGet(ownerDisplay, Content.Client.Power.PowerDeviceVisualLayers.Powered, out var panelSlot, false)
                : _sprites.LayerMapTryGet(ownerDisplay, "computerLayerScreen", out panelSlot, false);
            var panelState = aiCabinet ? "hydra" : mixer ? model.ID switch
                {
                    "CMU3DShipMedbayDispenser" => "mixer_screen",
                    "CMU3DShipLabDispenser" => "onlight",
                    _ => "industry_mixer0_screen"
                } :
                bank ? "multimonitormedium_on" :
                model.ReferenceState == "television" ? "detective_television" : "television_wallscreen";
            if (!aiCabinet && !bank && !mixer && (!_sprites.LayerMapTryGet(ownerDisplay, "computerLayerBody", out var bodySlot, false) || bodySlot != 0) ||
                !hasPanel || panelSlot != 1 ||
                !_sprites.TryGetLayer(ownerDisplay, 0, out var shellDisplay, false) ||
                !_sprites.TryGetLayer(ownerDisplay, panelSlot, out var panelDisplay, false) ||
                !shellDisplay.Visible || shellDisplay.State.Name != model.ReferenceState ||
                shellDisplay.ActualState?.DelayCount != 1 || panelDisplay.State.Name != panelState ||
                shellDisplay.Color != Color.White || panelDisplay.Color != Color.White ||
                mixer && (panelDisplay.ShaderPrototype != "unshaded" || panelDisplay.Texture != null ||
                    panelDisplay.Offset != Vector2.Zero || panelDisplay.Scale != Vector2.One ||
                    panelDisplay.Rotation != Angle.Zero || panelDisplay.DirOffset != SpriteComponent.DirectionOffset.None) ||
                shellDisplay.CopyToShaderParameters != null || panelDisplay.CopyToShaderParameters != null ||
                shellDisplay.DirOffset != SpriteComponent.DirectionOffset.None ||
                !Snapshot(shellDisplay).IdentityTransform ||
                !CMU3DSourceReference.Matches(Snapshot(shellDisplay).Rsi, model.ReferenceRsi))
                return false;
            // Each lit frame already contains the corresponding static case.
            if (panelDisplay.Visible)
                displayCase = shellDisplay;
        }
        SpriteComponent.Layer? cakeFilling = null;
        if (model.ID is "CMU3DMapFoodCakeAppleSlice" or "CMU3DMapFoodCakeLemonSlice" or "CMU3DMapFoodCakeOrangeSlice")
        {
            var fillingColor = model.ID switch
            {
                "CMU3DMapFoodCakeAppleSlice" => Color.FromHex("#ff4300"),
                "CMU3DMapFoodCakeLemonSlice" => Color.FromHex("#ffff00"),
                _ => Color.FromHex("#ff9900"),
            };
            Entity<SpriteComponent?> cake = (sprite.Owner, sprite);
            if (sprite.Color != Color.White ||
                !_sprites.TryGetLayer(cake, 0, out var wedge, false) ||
                !_sprites.TryGetLayer(cake, 1, out cakeFilling, false) ||
                !wedge.Visible || wedge.State.Name != "plain-slice" || wedge.Color != Color.White ||
                !cakeFilling.Visible || cakeFilling.State.Name != "alpha-slice-filling" || cakeFilling.Color != fillingColor ||
                cakeFilling.ActualState?.DelayCount != 1 || cakeFilling.ActualState.RsiDirections != RsiDirectionType.Dir1 ||
                cakeFilling.CopyToShaderParameters != null || cakeFilling.DirOffset != SpriteComponent.DirectionOffset.None ||
                !Snapshot(cakeFilling).IdentityTransform ||
                !CMU3DSourceReference.Matches(Snapshot(cakeFilling).Rsi, model.ReferenceRsi))
                return false;
        }
        SpriteComponent.Layer? medicalShell = null;
        if (model.ID == "CMU3DMapMedicalDispenser")
        {
            Entity<SpriteComponent?> dispenser = (sprite.Owner, sprite);
            if (sprite.Color != Color.White ||
                !_sprites.TryGetLayer(dispenser, 0, out medicalShell, false) ||
                !_sprites.TryGetLayer(dispenser, 1, out var displayLayer, false) ||
                !medicalShell.Visible || medicalShell.State.Name != "off" || medicalShell.Color != Color.White ||
                !displayLayer.Visible || displayLayer.State.Name != model.ReferenceState || displayLayer.Color != Color.White ||
                medicalShell.ActualState?.DelayCount != 1 || medicalShell.ActualState.RsiDirections != RsiDirectionType.Dir1 ||
                medicalShell.CopyToShaderParameters != null || medicalShell.DirOffset != SpriteComponent.DirectionOffset.None ||
                !Snapshot(medicalShell).IdentityTransform ||
                !CMU3DSourceReference.Matches(Snapshot(medicalShell).Rsi, model.ReferenceRsi))
                return false;
        }
        SpriteComponent.Layer? bottleBody = null;
        if (model.ID.StartsWith("CMU3DMapSmallCase", StringComparison.Ordinal))
        {
            Entity<SpriteComponent?> smallCase = (sprite.Owner, sprite);
            var pack = model.ReferencePrototype == "CMPackFlare";
            if (sprite.Color != Color.White ||
                !_sprites.LayerMapTryGet(smallCase, pack ? "emptyLayer" : "openLayer", out var first, false) ||
                !_sprites.LayerMapTryGet(smallCase, pack ? "fullLayer" : "closedLayer", out var last, false) ||
                first != (pack ? 0 : 1) || last != first + 1 ||
                !_sprites.TryGetLayer(smallCase, first, out var openedCase, false) ||
                !_sprites.TryGetLayer(smallCase, last, out var closedCase, false) ||
                openedCase.Visible == closedCase.Visible || openedCase.State.Name != (pack ? "m94_e" : "open") ||
                closedCase.State.Name != (pack ? "m94" : "closed"))
                return false;
            if (!pack)
            {
                var bodyState = model.ReferencePrototype switch
                {
                    "CMPillCanister" => "pill_canister",
                    "AU14PillCanisterAlbuterol" => "pill_canister5",
                    "RMCPillCanisterBicaridineNoSkill" => "pill_canister11",
                    "RMCPillCanisterInaprovalineNoSkill" => "pill_canister3",
                    _ => null,
                };
                if (bodyState == null ||
                    !_sprites.LayerMapTryGet(smallCase, "bottleSurfaceLayer", out var bottleSlot, false) || bottleSlot != 0 ||
                    !_sprites.TryGetLayer(smallCase, bottleSlot, out bottleBody, false) ||
                    !bottleBody.Visible || bottleBody.State.Name != bodyState || bottleBody.Color != Color.White ||
                    bottleBody.ActualState?.DelayCount != 1 || bottleBody.ActualState.RsiDirections != RsiDirectionType.Dir1 ||
                    bottleBody.CopyToShaderParameters != null || bottleBody.DirOffset != SpriteComponent.DirectionOffset.None ||
                    !Snapshot(bottleBody).IdentityTransform || !CMU3DSourceReference.Matches(Snapshot(bottleBody).Rsi, model.ReferenceRsi))
                    return false;
            }
        }
        SpriteComponent.Layer? boxPrint = null;
        if (model.ID.StartsWith("CMU3DMapPrintBox", StringComparison.Ordinal))
        {
            var printState = model.ReferencePrototype switch
            {
                "BoxCandle" => "candle",
                "BoxFlare" => "flare",
                "BoxInflatable" => "inflatable",
                "BoxMousetrap" => "mousetraps",
                "BoxMouthSwab" => "swab",
                "BoxSterileMask" => "sterile",
                "BoxTrashbag" => "trashbag",
                "BoxZiptie" => "ziptie",
                _ => null,
            };
            Entity<SpriteComponent?> cartonEntity = (sprite.Owner, sprite);
            if (printState == null || sprite.Color != Color.White ||
                !CMU3DSourceReference.Matches(model.ReferenceRsi, "Objects/Storage/boxes.rsi") ||
                !_sprites.TryGetLayer(cartonEntity, 0, out var paper, false) ||
                !_sprites.TryGetLayer(cartonEntity, 1, out boxPrint, false) ||
                !paper.Visible || paper.State.Name != model.ReferenceState || paper.Color != Color.White ||
                !boxPrint.Visible || boxPrint.State.Name != printState || boxPrint.Color != Color.White ||
                boxPrint.ActualState?.DelayCount != 1 || boxPrint.ActualState.RsiDirections != RsiDirectionType.Dir1 ||
                boxPrint.CopyToShaderParameters != null || boxPrint.DirOffset != SpriteComponent.DirectionOffset.None ||
                !Snapshot(boxPrint).IdentityTransform || !CMU3DSourceReference.Matches(Snapshot(boxPrint).Rsi, model.ReferenceRsi))
                return false;
        }
        SpriteComponent.Layer? signalCap = null;
        SpriteComponent.Layer? signalGlow = null;
        if (model.ID.StartsWith("CMU3DMapSignalControlBase", StringComparison.Ordinal))
        {
            Entity<SpriteComponent?> button = (sprite.Owner, sprite);
            if (!_sprites.TryGetLayer(button, 0, out var housing, false) ||
                !_sprites.TryGetLayer(button, 1, out var cap, false) ||
                !_sprites.TryGetLayer(button, 2, out var glow, false) ||
                !housing.Visible || housing.State.Name != "base" ||
                !cap.Visible || cap.State.Name != "button" || !Snapshot(cap).IdentityTransform ||
                !glow.Visible || glow.State.Name != "button-unshaded" || glow.ShaderPrototype != "unshaded" ||
                glow.Texture != null || glow.Offset != Vector2.Zero || glow.Rotation != Angle.Zero || glow.Scale != Vector2.One)
                return false;
            foreach (var overlay in new[] { cap, glow })
            {
                if (overlay.Color != Color.White || overlay.CopyToShaderParameters != null ||
                    overlay.DirOffset != SpriteComponent.DirectionOffset.None ||
                    overlay.ActualState?.RsiDirections != RsiDirectionType.Dir4 || overlay.ActualState.DelayCount != 1 ||
                    !CMU3DSourceReference.Matches(Snapshot(overlay).Rsi, model.ReferenceRsi))
                    return false;
            }
            signalCap = cap;
            signalGlow = glow;
        }
        SpriteComponent.Layer? coveredCrystal = null;
        if (model.ID == "CMU3DMapHunterAidCMUYautjaAutoInjector" ||
            model.ID.StartsWith("CMU3DMapHunterKitAutoInjectorCrystal", StringComparison.Ordinal))
        {
            Entity<SpriteComponent?> crystal = (sprite.Owner, sprite);
            if (!_sprites.LayerMapTryGet(crystal, SolutionContainerLayers.Fill, out var overlay, false) ||
                overlay != 1 || !_sprites.TryGetLayer(crystal, 0, out var shell, false) ||
                !_sprites.TryGetLayer(crystal, overlay, out var liquid, false) ||
                !shell.Visible || shell.State.Name != "crystal" || liquid.State.Name != "thwei_1" ||
                shell.CopyToShaderParameters != null || shell.DirOffset != SpriteComponent.DirectionOffset.None ||
                !Snapshot(shell).IdentityTransform || shell.Color != Color.White ||
                !CMU3DSourceReference.Matches(Snapshot(shell).Rsi, model.ReferenceRsi))
                return false;
            // Every frame of the full overlay replaces the entire crystal.
            // Keep its actual animation frame as the basis for normal validation.
            if (liquid.Visible)
            {
                if (liquid.Color != Color.White || liquid.ActualState == null)
                    return false;
                coveredCrystal = shell;
            }
        }
        SpriteComponent.Layer? medicalMark = null;
        if (model.ID == "CMU3DMapBundledTentStandardMedical")
        {
            Entity<SpriteComponent?> tent = (sprite.Owner, sprite);
            if (!_sprites.TryGetLayer(tent, 0, out var canvas, false) ||
                !_sprites.TryGetLayer(tent, 1, out var mark, false) ||
                !canvas.Visible || canvas.State.Name != "base_tent" ||
                !mark.Visible || mark.State.Name != "med_base" || mark.ActualState == null ||
                mark.Color != Color.White || mark.Texture != null || mark.Shader != null ||
                mark.ShaderPrototype != null || mark.CopyToShaderParameters != null ||
                mark.DirOffset != SpriteComponent.DirectionOffset.None || !Snapshot(mark).IdentityTransform ||
                !CMU3DSourceReference.Matches(Snapshot(mark).Rsi, model.ReferenceRsi))
                return false;
            medicalMark = mark;
        }
        SpriteComponent.Layer? coveredBoot = null;
        if (model.ID is "CMU3DMapCMBootsBlack" or "CMU3DMapRMCShoesJackboots" or
            "CMU3DMapCMBootsThigh" or "CMU3DMapCMBootsJungleFilled" or "CMU3DMapAU14BootsJungle" or
            "CMU3DMapRMCBootsCBRN" or "CMU3DMapRMCBootsRoyal")
        {
            Entity<SpriteComponent?> boot = (sprite.Owner, sprite);
            if (!_sprites.LayerMapTryGet(boot, CMItemSlotsLayers.Fill, out var fillSlot, false) || fillSlot != 1 ||
                !_sprites.TryGetLayer(boot, fillSlot, out var fill, false) ||
                !_sprites.TryGetLayer(boot, 0, out var bootBase, false) ||
                !bootBase.Visible || bootBase.State.Name != "icon" || fill.State.Name != "filled" ||
                bootBase.CopyToShaderParameters != null || bootBase.DirOffset != SpriteComponent.DirectionOffset.None ||
                !Snapshot(bootBase).IdentityTransform || bootBase.Color != Color.White ||
                !CMU3DSourceReference.Matches(Snapshot(bootBase).Rsi, model.ReferenceRsi))
                return false;
            // The filled icon covers every painted pixel of the original pair.
            if (fill.Visible && fill.Color.A > 0)
                coveredBoot = bootBase;
        }
        SpriteComponent.Layer? assemblyBase = null;
        // The lantern's lit pose includes its base. The live light layer owns the switch.
        var tactical = model.ID == "CMU3DMapTacticalLantern";
        if (tactical && MetaData(sprite.Owner).EntityPrototype?.ID != model.ReferencePrototype)
            return false;
        if (tactical ||
            model.ID.StartsWith("CMU3DHunterShelfSupplyRMCFlashlightLanternYautjaSouth", StringComparison.Ordinal) ||
            model.ID.StartsWith("CMU3DMapHunterKitLantern", StringComparison.Ordinal))
        {
            Entity<SpriteComponent?> lantern = (sprite.Owner, sprite);
            if (!_sprites.LayerMapTryGet(lantern, "light", out var lightSlot, false) || lightSlot != 1 ||
                !_sprites.TryGetLayer(lantern, 0, out var housing, false) ||
                !_sprites.TryGetLayer(lantern, lightSlot, out var glow, false) ||
                !housing.Visible || housing.State.Name != (tactical ? "lantern" : "yautja") ||
                glow.State.Name != (tactical ? "lantern-on" : "yautja-on") ||
                housing.ActualState?.DelayCount != 1 || housing.Color != Color.White ||
                housing.CopyToShaderParameters != null || housing.DirOffset != SpriteComponent.DirectionOffset.None ||
                !Snapshot(housing).IdentityTransform ||
                !CMU3DSourceReference.Matches(Snapshot(housing).Rsi, model.ReferenceRsi))
                return false;
            if (glow.Visible)
            {
                if (glow.Color != Color.White || glow.ActualState?.DelayCount != 1)
                    return false;
                assemblyBase = housing;
            }
        }
        if (model.ID == "CMU3DShipAirlockAssembly")
        {
            Entity<SpriteComponent?> frame = (sprite.Owner, sprite);
            if (_sprites.LayerMapTryGet(frame, Content.Shared.Construction.ConstructionVisuals.Layer, out var slot, false) &&
                slot > 0 && _sprites.TryGetLayer(frame, slot, out var overlay, false) &&
                overlay.Visible && overlay.State.Name == "as_0")
            {
                // The construction visualizer repeats the opaque stock frame over its base.
                if (!_sprites.TryGetLayer(frame, 0, out var original, false) ||
                    !original.Visible || original.State.Name != "as_0" || !Snapshot(original).IdentityTransform ||
                    original.Color != Color.White || original.Texture != null || original.CopyToShaderParameters != null ||
                    original.DirOffset != SpriteComponent.DirectionOffset.None ||
                    !CMU3DSourceReference.Matches(Snapshot(original).Rsi, model.ReferenceRsi))
                    return false;
                assemblyBase = original;
            }
        }
        foreach (var layer in sprite.AllLayers)
        {
            if (ReferenceEquals(layer, assemblyBase) || ReferenceEquals(layer, medicalMark) || ReferenceEquals(layer, signalCap) || ReferenceEquals(layer, signalGlow))
                continue;
            if (ReferenceEquals(layer, displayCase) || ReferenceEquals(layer, coveredRack) || ReferenceEquals(layer, blankLock) || ReferenceEquals(layer, weldOverlay) ||
                ReferenceEquals(layer, coveredPipe) || ReferenceEquals(layer, cakeFilling) || ReferenceEquals(layer, medicalShell) || ReferenceEquals(layer, bottleBody) || ReferenceEquals(layer, boxPrint) || ReferenceEquals(layer, coveredCrystal) || ReferenceEquals(layer,pizzaBase) || ReferenceEquals(layer,coveredBoot) || ReferenceEquals(layer,coveredDrawer) ||
                ReferenceEquals(layer, coveredMedical) || ReferenceEquals(layer, coveredTray) || ReferenceEquals(layer, coveredBookcase) || ReferenceEquals(layer, maskRubber))
                continue;
            if (!layer.Visible || layer.Color.A <= 0 || !layer.RsiState.IsValid && layer.Texture == null)
                continue;
            if (basis != null || layer is not SpriteComponent.Layer actual)
                return false;
            basis = actual;
        }
        if (basis?.ActualState == null ||
            model.SourcePinnedFacing && (!sprite.NoRotation || !sprite.EnableDirectionOverride || sprite.SnapCardinals ||
                sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
                (int)sprite.DirectionOverride.Convert(basis.ActualState.RsiDirections) != model.ReferenceDirection) ||
            (model.SourceSpriteRotates || model.SourcePinnedFacing) && basis.CopyToShaderParameters != null ||
            opening && (basis.CopyToShaderParameters != null || basis.ActualState.DelayCount != 1))
            return false;
        var directions = basis.ActualState.RsiDirections switch
        {
            RsiDirectionType.Dir1 => 1,
            RsiDirectionType.Dir4 => 4,
            _ => 8,
        };
        // CMU14 - one idle icon, four directions in the primed state.
        if (directions == 1 && basis.State.Name == "icon" && model.SourceDirections == 4 &&
            model.ReferencePrototype == "RMCGrenadeIncendiary" &&
            model.ReferenceRsi == "_RMC14/Objects/Weapons/Grenades/m40hidp.rsi" &&
            model.ID is "CMU3DTimerRMCGrenadeIncendiarySouth" or "CMU3DTimerRMCGrenadeIncendiaryNorth" or
                "CMU3DTimerRMCGrenadeIncendiaryEast" or "CMU3DTimerRMCGrenadeIncendiaryWest")
            directions = 4;
        var layerSource = Snapshot(basis);
        if (model.ID is "CMU3DMapWorkToolCMWelderSmall" or "CMU3DMapWorkToolRMCWelderIndustrial" or
            "CMU3DMapWorkToolRMCWelderPVE")
        {
            // The active frame replaces the entire icon with unshaded art.
            // The original active layer supplies its own animation clock.
            if (basis.State.Name == "welder_on")
            {
                if (basis.ShaderPrototype != "unshaded" || basis.Texture != null ||
                    basis.Offset != Vector2.Zero || basis.Scale != Vector2.One || basis.Rotation != Angle.Zero)
                    return false;
                layerSource = layerSource with { IdentityTransform = true };
            }
            else if (basis.State.Name != "icon")
                return false;
        }
        if (model.ID == "CMU3DMapHunterAidCMUYautjaRope")
        {
            // The three source stack states already include the tan layer modulation.
            if (layerSource.Color != Color.FromHex("#D2B48C"))
                return false;
            layerSource = layerSource with { Color = Color.White };
        }
        var litCrt = model.ID == "CMU3DShipWoodTelevision" && displayCase != null &&
                     basis.ShaderPrototype == "unshaded" && basis.Texture == null &&
                     basis.Offset == Vector2.Zero && basis.Scale == Vector2.One && basis.Rotation == Angle.Zero;
        if (litCrt || mixer && displayCase != null)
            layerSource = layerSource with { IdentityTransform = true };
        if (weldOverlay != null)
            layerSource = layerSource with { State = "welded" };
        if (basis.DirOffset != SpriteComponent.DirectionOffset.None)
            layerSource = layerSource with { IdentityTransform = false };
        var scale = sprite.Scale;
        if (model.ID == "CMU3DMapToyPlushieLizardMirrored")
        {
            if (scale != new Vector2(-1, 1))
                return false;
            // Reflection is baked into the authored fabric and silhouette.
            scale = Vector2.One;
        }
        var matched = CMU3DSpriteAppearance.TryParts(model, layerSource, placedMaterialOffset ? model.SourceSpriteOffset : sprite.Offset, scale,
            (float) sprite.Rotation.Theta, directions, basis.ActualState.DelayCount, false, out parts, out key);
        if (matched && litCrt)
        {
            // The powered screen covers just the 11 by 10 pixel CRT, leaving the wooden rails shaded.
            parts = parts.Select(p => p.Label != "CRT" ? p : new CMU3DModelPart
            {
                Label = p.Label, Min = p.Min, Max = p.Max, Shape = p.Shape, Color = p.Color,
                Surface = p.Surface, SurfaceAxis = p.SurfaceAxis, Unshaded = true,
            }).ToArray();
            key += ":litCRT";
        }
        if (matched && mixer && parts.Any(part => part.Unshaded != (displayCase != null && part.Label == "Screen")))
            return false;
        if (matched && maskState != null)
            key = maskState + ":" + key;
        return matched;
    }

    private bool TryGravityDisplay(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        Entity<SpriteComponent?> owner = (sprite.Owner, sprite);
        if (sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.LayerMapTryGet(owner, "base", out var basisIndex, false) || basisIndex != 0 ||
            !_sprites.LayerMapTryGet(owner, "core", out var coreIndex, false) || coreIndex != 1 ||
            !_sprites.TryGetLayer(owner, basisIndex, out var basis, false) ||
            !_sprites.TryGetLayer(owner, coreIndex, out var core, false) ||
            basis.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
            basis.State.Name is not ("on" or "off") || core.Visible != (basis.State.Name == "on") ||
            basis.CopyToShaderParameters != null || basis.DirOffset != SpriteComponent.DirectionOffset.None)
            return false;
        foreach (var layer in sprite.AllLayers)
            if (layer != basis && layer != core && layer.Visible)
                return false;
        var source = Snapshot(basis);
        var count = 1;
        if (core.Visible)
        {
            if (core.State.Name != "activated" || core.Color != Color.White || core.ShaderPrototype != "unshaded" ||
                core.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 4 } ||
                core.Scale != Vector2.One || core.Rotation != Angle.Zero || core.Offset != Vector2.Zero ||
                core.CopyToShaderParameters != null || core.Texture != null ||
                core.DirOffset != SpriteComponent.DirectionOffset.None ||
                !CMU3DSourceReference.Matches(Snapshot(core).Rsi, "Structures/Machines/gravity_generator_core.rsi"))
                return false;
            // Only the original core layer advances the composite display clock.
            source = source with { Frame = core.AnimationFrame };
            count = core.ActualState.DelayCount;
        }
        return CMU3DSpriteAppearance.TryParts(model, source, sprite.Offset, sprite.Scale,
            (float) sprite.Rotation.Theta, 1, count, false, out parts, out key);
    }

    private bool TryBrigDisplay(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        Entity<SpriteComponent?> owner = (sprite.Owner, sprite);
        if (!_sprites.TryGetLayer(owner, 0, out var screen, false) || screen.State.Name != "signalscreen" ||
            !CMU3DSpriteAppearance.TryParts(model, Snapshot(screen), sprite.Offset, sprite.Scale,
                (float) sprite.Rotation.Theta, 1, 1, false, out var housing, out key))
            return false;

        // TextScreenSystem reserves five cells and one scrolling cell. Its layer
        // offsets, colors and states are authoritative, including a blank row.
        var display = new List<CMU3DModelPart>(housing);
        var index = 0;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer == screen)
                continue;
            if (layer is not SpriteComponent.Layer glyph || index >= 6 ||
                !_sprites.LayerMapTryGet(owner, "textMapKey0" + index, out var mapped, false) ||
                mapped != ++index || glyph.Texture != null || glyph.Shader != null || glyph.ShaderPrototype != null ||
                glyph.Rotation != Angle.Zero || glyph.Scale != Vector2.One || glyph.AnimationFrame != 0 ||
                glyph.CopyToShaderParameters != null || glyph.DirOffset != SpriteComponent.DirectionOffset.None ||
                !CMU3DSourceReference.Matches(Snapshot(glyph).Rsi, "Effects/text.rsi"))
                return false;
            if (!glyph.Visible || glyph.Color.A <= 0)
                continue;
            var mask = TimerGlyph(glyph.State.Name);
            if (mask < 0 || !float.IsFinite(glyph.Offset.X) || !float.IsFinite(glyph.Offset.Y))
                return false;
            if (mask == 0)
                continue;
            key += $"|{mask}/{glyph.Offset}/{glyph.Color}";
            for (var row = 0; row < 6; row++)
            for (var col = 0; col < 4; col++)
            {
                if ((mask & (1 << (4 * row + col))) == 0)
                    continue;
                var x = glyph.Offset.X + (col - 2) / 32f;
                var z = 2.08f + (glyph.Offset.Y * 32 - row - 2) * .0234375f;
                display.Add(new CMU3DModelPart
                {
                    Label = "Timer pixel",
                    Min = new Vector3(x, -.496f, z - .0234375f),
                    Max = new Vector3(x + 1f / 32, -.494f, z),
                    Color = glyph.Color,
                });
            }
        }
        parts = display;
        return true;
    }

    private bool TryDroppedLight(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        Entity<SpriteComponent?> light = (sprite.Owner, sprite);
        if (sprite.Color != Color.White || sprite.LayerData.Count != 3 ||
            !_sprites.LayerMapTryGet(light, ExpendableLightVisualLayers.Base, out var body, false) || body != 0 ||
            !_sprites.LayerMapTryGet(light, ExpendableLightVisualLayers.Glow, out var glow, false) || glow != 1 ||
            !_sprites.LayerMapTryGet(light, ExpendableLightVisualLayers.Overlay, out var overlay, false) || overlay != 2)
            return false;
        var shell = sprite.LayerData[body];
        var flame = sprite.LayerData[glow];
        var cap = sprite.LayerData[overlay];
        if (!shell.Visible || !cap.Visible || shell.State.Name != "flare" || flame.State.Name != "flare_flame" ||
            cap.State.Name is not ("overlay" or "flare_spent") || flame.Visible && cap.State.Name != "overlay" ||
            shell.Color != Color.White || cap.Color != Color.White)
            return false;
        foreach (var layer in sprite.LayerData)
        {
            var source = Snapshot(layer);
            if (layer.ActualState == null || layer.ActualState.RsiDirections != RsiDirectionType.Dir1 ||
                layer.CopyToShaderParameters != null || layer.DirOffset != SpriteComponent.DirectionOffset.None ||
                !source.IdentityTransform || !CMU3DSourceReference.Matches(source.Rsi, model.ReferenceRsi))
                return false;
        }
        var expected = model.ReferencePrototype switch
        {
            "CMFlare" => "#FFA7A7",
            "RuMCFlareWhite" => "#F5E6C8",
            _ => "#A7FFA7",
        };
        if (flame.Visible && flame.Color != Color.FromHex(expected))
            return false;
        var active = flame.Visible ? flame : cap.State.Name == "flare_spent" ? cap : shell;
        // The glow frames already include the stock layer modulation.
        return CMU3DSpriteAppearance.TryParts(model, Snapshot(active) with { Color = Color.White },
            sprite.Offset, sprite.Scale, (float)sprite.Rotation.Theta, 1, active.ActualState!.DelayCount,
            false, out parts, out key);
    }

    internal bool TryPlacedMaterialOffset(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        float entityYaw, out Vector2 translation)
    {
        translation = Vector2.Zero;
        if (model.ID.StartsWith("CMU3DMapIceSlabTray", StringComparison.Ordinal) && sprite.Offset == Vector2.Zero)
        {
            // Full-width Shiva trays have slightly off-grid lateral positions in the second row.
            var tray = Transform(uid);
            var dx = MathF.Floor(tray.LocalPosition.X) + .5f - tray.LocalPosition.X;
            if (tray.GridUid == tray.ParentUid && tray.LocalRotation == Angle.Zero && MathF.Abs(dx) <= .04f)
            {
                translation = CMU3DSpriteAppearance.RotateOffset(new Vector2(dx, 0), entityYaw);
                return true;
            }
        }
        if (model.ID.StartsWith("CMU3DMapKevlonRoll",StringComparison.Ordinal) && model.SourceDirections==4 &&
            model.ReferenceRsi==CMU3DSceneCatalog.RollRsi && MetaData(uid).EntityPrototype?.ID=="CMSheetPlasteel1" &&
            float.IsFinite(entityYaw) && float.IsFinite(sprite.Offset.X) && float.IsFinite(sprite.Offset.Y) &&
            MathF.Abs(sprite.Offset.X)<=32 && MathF.Abs(sprite.Offset.Y)<=32)
        {
            translation=CMU3DSpriteAppearance.RotateOffset(sprite.Offset,entityYaw);
            return true;
        }
        var throughLadder = model.ID == "CMU3DArchRMCLadderThrough" && model.FloorOpening != null &&
                            model.ReferencePrototype == "RMCLadderThrough" &&
                            CMU3DSourceReference.Matches(model.ReferenceRsi, "_RMC14/Structures/ladder.rsi");
        var streamerPole = model.ReferencePrototype == "RMCStreamerPole" && MetaData(uid).EntityPrototype?.ID == "RMCStreamerPole" &&
                           model.SourceSpriteRotates && model.SourceDirections == 4 &&
                           CMU3DSourceReference.Matches(model.ReferenceRsi, "_RMC14/Structures/Furniture/bobda_streamers.rsi");
        var fixedSceneryRsi = model.ReferencePrototype switch
        {
            "RMCTreeJoshua" => "_RMC14/Structures/Flora/Trees/joshua.rsi",
            "RMCBoulderLarge" or "RMCBoulderLarge1" => "_RMC14/Structures/Flora/large_boulder.rsi",
            "RMCBoulderWide" => "_RMC14/Structures/Flora/wide_boulder.rsi",
            _ => null
        };
        if (fixedSceneryRsi != null && sprite.NoRotation && model.Placement == "floor" &&
            !model.SourceSpriteRotates && model.SourceDirections == 1 && MetaData(uid).EntityPrototype?.ID == model.ReferencePrototype &&
            CMU3DSourceReference.Matches(model.ReferenceRsi, fixedSceneryRsi) && sprite.Offset != model.SourceSpriteOffset &&
            MathF.Abs(sprite.Offset.X) <= 32 && MathF.Abs(sprite.Offset.Y) <= 32)
        {
            translation = sprite.Offset - model.SourceSpriteOffset;
            return true;
        }
        var rotatingFloor = (model.SourceSpriteRotates || throughLadder) && model.UseEntityRotation && model.SourceDirections == 1 &&
            (throughLadder || model.ID.StartsWith("CMU3DColonyRMCContainer", StringComparison.Ordinal) &&
             CMU3DSourceReference.Matches(model.ReferenceRsi, "_RMC14/Structures/containers.rsi") ||
             model.ID == "CMU3DPlanetRMCGraveCross" && model.ReferencePrototype == "RMCGraveCross" &&
             CMU3DSourceReference.Matches(model.ReferenceRsi, "_RMC14/Structures/Furniture/cross.rsi"));
        if (model.Placement == "floor" && (streamerPole || rotatingFloor) && float.IsFinite(entityYaw) &&
            sprite.Offset != model.SourceSpriteOffset && float.IsFinite(sprite.Offset.X) && float.IsFinite(sprite.Offset.Y) &&
            MathF.Abs(sprite.Offset.X) <= 32 && MathF.Abs(sprite.Offset.Y) <= 32)
        {
            translation = CMU3DSpriteAppearance.RotateOffset(sprite.Offset - model.SourceSpriteOffset, entityYaw);
            return true;
        }
        if (sprite.Offset == Vector2.Zero || model.SourceSpriteOffset != Vector2.Zero ||
            model.Placement != "surface" || !model.SourceSpriteRotates || !model.UseEntityRotation ||
            model.SourceDirections != 1)
            return false;
        string? source = model.ReferencePrototype is "RMCFlowerVase" or "RMCFlowerVaseBlue"
            ? "_RMC14/Objects/Misc/flower_vase.rsi"
            : (TryComp<StackComponent>(uid, out var stack) ? stack.StackTypeId.Id : null) switch
        {
            "CMSteel" => "_RMC14/Objects/Materials/Sheets/metal.rsi",
            "CMPlasteel" => "_RMC14/Objects/Materials/Sheets/plasteel.rsi",
            "RMCPlastic" => "_RMC14/Objects/Materials/Sheets/plastic.rsi",
            "RMCWood" => "_RMC14/Objects/Materials/Sheets/wood.rsi",
            _ => null
        };
        if (model.ID.StartsWith("CMU3DMapCondiment",StringComparison.Ordinal))
        {
            source = MetaData(uid).EntityPrototype?.ID switch
            {
                "RMCCondimentSmallSalt" or "RMCCondimentSmallPepper" or "RMCCondimentEnzyme" or
                    "RMCCondimentKetchup" or "RMCCondiment" or "RMCCondimentSugar" => "_RMC14/Objects/Consumable/Food/condiments.rsi",
                "RMCCondimentHotsauceFranks" => "_RMC14/Objects/Consumable/Food/Sauces/franks.rsi",
                "RMCCondimentHotsauceSriracha" => "_RMC14/Objects/Consumable/Food/Sauces/sriracha.rsi",
                _ => null,
            };
        }
        if (model.ID=="CMU3DMapFirstAidCase" && MathF.Abs(sprite.Offset.X)<=.5f && MathF.Abs(sprite.Offset.Y)<=.5f)
            source="_RMC14/Objects/Medical/first_aid_kits.rsi";
        if (model.ID == "CMU3DMapRMCMaskKutjevoRespirator" &&
            MetaData(uid).EntityPrototype?.ID == "RMCMaskKutjevoRespirator")
            source = "_RMC14/Objects/Clothing/Mask/kutjevo_respirator.rsi";
        if (model.ID == "CMU3DMapRMCBriefcase" && MetaData(uid).EntityPrototype?.ID == "RMCBriefcase")
            source = "_RMC14/Objects/Storage/Briefcases/brown.rsi";
        if (model.ID == "CMU3DMapRMCDiamondOre1" && MetaData(uid).EntityPrototype?.ID == "RMCDiamondOre1")
            source = "_RMC14/Objects/Materials/ore.rsi";
        if (model.ID == "CMU3DUtilityRMCBinocularsCivCloud" && MetaData(uid).EntityPrototype?.ID == "RMCBinocularsCiv")
            source = "_RMC14/Objects/Devices/binoculars.rsi";
        if (model.ID == "CMU3DColonyGarmentAU14MaskGasRMC" &&
            MetaData(uid).EntityPrototype?.ID == "AU14MaskGasRMC")
            source = "CMU14/Clothing/RMC/mask/gasmask.rsi";
        if (model.ID == "CMU3DColonyGarmentRMCJumpsuitLiaisonBlackSuitskirt" &&
            MetaData(uid).EntityPrototype?.ID == "RMCJumpsuitLiaisonBlackSuitskirt")
            source = "_RMC14/Objects/Clothing/Uniforms/Liaison/corporate_black_suitskirt.rsi";
        if (model.ID == "CMU3DMapFieldMonocular" && MetaData(uid).EntityPrototype?.ID == "RMCBinocularsPVE")
            source = "CMU14/Objects/Devices/monocular.rsi";
        if (model.ID is ("CMU3DPen" or "CMU3DCMPenClickyInheritedMiscCloud" or "CMU3DCMPenFountainInheritedMiscCloud") &&
            MetaData(uid).EntityPrototype?.ID == model.ReferencePrototype)
            source = "_RMC14/Objects/Misc/paper.rsi";
        if ((model.ID.StartsWith("CMU3DMapFurnitureKit",StringComparison.Ordinal) ||
             model.ID.StartsWith("CMU3DMapSpentCaseProp",StringComparison.Ordinal)) &&
            MetaData(uid).EntityPrototype?.ID == model.ReferencePrototype)
        {
            if (model.ID.StartsWith("CMU3DMapFurnitureKit",StringComparison.Ordinal))
                source="_RMC14/Objects/Materials/table_parts.rsi";
            else if (model.ID.StartsWith("CMU3DMapSpentCaseProp",StringComparison.Ordinal))
                source="_RMC14/Objects/Misc/spent_casing.rsi";
        }
        if (model.ID.StartsWith("CMU3DMapPocket", StringComparison.Ordinal) &&
            MetaData(uid).EntityPrototype?.ID == model.ReferencePrototype &&
            model.ReferenceRsi?.StartsWith("_RMC14/Objects/Consumable/Smokeables/", StringComparison.Ordinal) == true)
            source = model.ReferenceRsi;
        if (!CMU3DSourceReference.Matches(source, model.ReferenceRsi) ||
            !float.IsFinite(sprite.Offset.X) || !float.IsFinite(sprite.Offset.Y) ||
            MathF.Abs(sprite.Offset.X) > 32 || MathF.Abs(sprite.Offset.Y) > 32)
            return false;
        translation = CMU3DSpriteAppearance.RotateOffset(sprite.Offset, entityYaw);
        return true;
    }
}
