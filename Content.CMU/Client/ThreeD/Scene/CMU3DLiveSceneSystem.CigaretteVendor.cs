using System.Numerics;
using Content.Client.VendingMachines;
using Content.Client.Wires.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private Vector2 EquipmentWallOffset(EntityUid uid)
    {
        var owner = Transform(uid);
        foreach (var row in _ordered)
        {
            if (row.Meta.EntityPrototype?.ID != "CMWallMetalAlmayer" ||
                _catalog?.Resolve("CMWallMetalAlmayer") is not { Exact: true } ||
                !row.Sprite.Visible || TerminatingOrDeleted(row.Uid))
                continue;
            var wall = Transform(row.Uid);
            if (wall.ParentUid != owner.ParentUid ||
                Vector2.Distance(wall.LocalPosition - owner.LocalPosition, new Vector2(0, .55f)) >= .0001f)
                continue;
            var outward = _transform.GetWorldPosition(owner) - _transform.GetWorldPosition(wall);
            return Vector2.Normalize(outward) * .302f;
        }
        return Vector2.Zero;
    }

    internal bool TryCigaretteVendorParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var equipment = model.ID == "CMU3DShipEquipmentVendor";
        var shop = model.ID.StartsWith("CMU3DShopCabinet",StringComparison.Ordinal);
        var cash = shop || MetaData(uid).EntityPrototype?.ID is "AU14CashVendorSnackMachine" or "AU14CashVendorCigarettes" or "CMUCashVendorCigsElectro";
        if (!sprite.Visible || sprite.NoRotation || sprite.SnapCardinals == cash || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero || sprite.Offset != Vector2.Zero ||
            !_sprites.TryGetLayer((uid,sprite),0,out var basis,false) || !basis.Visible ||
            !_sprites.TryGetLayer((uid,sprite),1,out var light,false) ||
            basis.State.Name is not ("off" or "broken") || light.State.Name is not ("off" or "normal-unshaded") &&
            !(equipment && light.State.Name is "deny-unshaded" or "eject-unshaded") ||
            light.Visible && basis.State.Name != "off")
            return false;

        SpriteComponent.Layer? panel = null;
        var chess = model.ID == "CMU3DShopCabinetShipChess";
        if (model.ID == "CMU3DShopCabinetShipCircuits" &&
            (!_sprites.LayerMapTryGet((uid,sprite),VendingMachineVisualLayers.Base,out var boardBase,false) || boardBase != 0 ||
             !_sprites.LayerMapTryGet((uid,sprite),VendingMachineVisualLayers.BaseUnshaded,out var boardLamp,false) || boardLamp != 1))
            return false;
        if (cash)
        {
            if (basis.State.Name != "off" || light.State.Name != "normal-unshaded")
                return false;
        }
        else if (!_sprites.LayerMapTryGet((uid,sprite),VendingMachineVisualLayers.Base,out var bi,false) || bi != 0 ||
                 !_sprites.LayerMapTryGet((uid,sprite),VendingMachineVisualLayers.BaseUnshaded,out var li,false) || li != 1 ||
                 !_sprites.LayerMapTryGet((uid,sprite),WiresVisualLayers.MaintenancePanel,out var pi,false) || pi != 2 ||
                 !_sprites.TryGetLayer((uid,sprite),pi,out panel,false) || panel.State.Name != "panel")
            return false;

        foreach (var layer in sprite.AllLayers)
        {
            if (layer != basis && layer != light && layer != panel)
            {
                if (layer.Visible && (layer.RsiState.IsValid || layer.Texture != null))
                    return false;
                continue;
            }
            if (layer is not SpriteComponent.Layer actual || actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1 } state ||
                (!(shop || equipment) || layer!=light) && (state.DelayCount!=1 || actual.AnimationFrame!=0) || actual.Texture != null || actual.Color != Color.White ||
                actual.Scale != Vector2.One || actual.Offset != Vector2.Zero || actual.Rotation != Angle.Zero ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                (layer == light && !chess ? actual.ShaderPrototype != "unshaded" : actual.ShaderPrototype != null || actual.Shader != null) ||
                !CMU3DSourceReference.Matches(((ISpriteLayer)actual).ActualRsi?.Path.ToString(),model.ReferenceRsi))
                return false;
        }
        var selected = light.Visible ? light : basis;
        if (!CMU3DSpriteAppearance.TryParts(model,Snapshot(selected) with { IdentityTransform = true },
                Vector2.Zero,Vector2.One,0,1,selected.ActualState!.DelayCount,false,out parts,out key))
            return false;
        if (light.Visible && light.State.Name == "off")
        {
            var bright = new List<CMU3DModelPart>(parts.Count);
            foreach (var part in parts)
            {
                bright.Add(part.Surface != null && part.Label.EndsWith(" face",StringComparison.Ordinal)
                    ? new CMU3DModelPart { Label=part.Label, Min=part.Min, Max=part.Max, Color=part.Color,
                        Shape=part.Shape, Yaw=part.Yaw, Pitch=part.Pitch, Surface=part.Surface,
                        SurfaceAxis=part.SurfaceAxis, SurfaceFlipU=part.SurfaceFlipU, Unshaded=true }
                    : part);
            }
            parts = bright;
            key += ":bright-off";
        }
        if (panel is { Visible:true })
        {
            if (!model.SpriteStates.TryGetValue("panel",out var pose) || pose.Frames.Count != 1)
                return false;
            foreach (var part in pose.Frames[0].Parts)
            {
                if (part.Label != "Wiring panel")
                    continue;
                parts = [..parts,part];
                key += ":panel";
            }
        }
        return true;
    }
}
