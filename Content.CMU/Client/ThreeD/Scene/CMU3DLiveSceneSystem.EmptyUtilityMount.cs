using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Content.Shared._RMC14.Dropship.AttachmentPoint;
using Content.Shared._RMC14.Dropship.Weapon;
using Content.Shared._RMC14.Dropship.Utility.Components;
using Robust.Client.GameObjects;
// CMU14 - empty dropship engine socket.
using Robust.Shared.Containers;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    [Dependency] private SharedAppearanceSystem _mountAppearance = default!;
    private readonly HashSet<EntityUid> _publishedEmptyMounts = [];
    private readonly HashSet<EntityUid> _pendingEmptyMounts = [];

    internal bool UtilityMountChanged(HashSet<EntityUid> mounts)
    {
        foreach (var uid in mounts)
        {
            if (!TryComp<SpriteComponent>(uid, out var sprite))
                return true;
            var reference = MetaData(uid).EntityPrototype?.ID;
            if (reference == "Mannequin")
            {
                if (!EmptyDisplayForm(uid, sprite))
                    return true;
                continue;
            }
            if (reference != null && _catalog?.Resolve(reference) is {} match && match.Model.EmptyHullMount)
            {
                if (!HullMountEmpty(uid, sprite, match.Model))
                    return true;
            }
            else if (!UtilityMountEmpty(uid, sprite))
                return true;
        }
        return false;
    }

    internal bool HullMountEmpty(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model)
    {
        // Map-initialized engine sockets have no visual data. Removing the item clears
        // both fields and leaves the stock directional rendering flags enabled.
        var clearedEngine = false;
        if (model.ReferencePrototype == "RMCEngineAttachmentPoint")
        {
            var hasArt = _mountAppearance.TryGetData(uid, DropshipUtilityVisuals.Sprite, out object? art);
            var hasState = _mountAppearance.TryGetData(uid, DropshipUtilityVisuals.State, out object? state);
            if (hasArt != hasState || hasArt && (art is not "" || state is not ""))
                return false;
            clearedEngine = hasArt;
        }
        var directed = sprite.NoRotation || sprite.EnableDirectionOverride || sprite.GranularLayersRendering;
        if (directed)
        {
            if (!clearedEngine || !sprite.NoRotation || !sprite.EnableDirectionOverride || !sprite.GranularLayersRendering)
                return false;
            if (Transform(uid).GridUid is { } grid &&
                sprite.DirectionOverride != (_transform.GetWorldRotation(uid) - _transform.GetWorldRotation(grid)).GetCardinalDir())
                return false;
        }
        if (model.ReferencePrototype != MetaData(uid).EntityPrototype?.ID || !model.EmptyHullMount ||
            sprite.Color != Color.White || sprite.Offset != Vector2.Zero || sprite.Scale != Vector2.One ||
            sprite.Rotation != Angle.Zero || sprite.SnapCardinals || _sprites.GetPostShaders(sprite).Count != 0)
            return false;
        bool Occupied(string slot) => _containers.TryGetContainer(uid, slot, out var container) &&
            (container.Count != 0 || container.PvsDetachedEntities.Count != 0);
        if (TryComp<DropshipWeaponPointComponent>(uid,out var weapon))
        {
            if (Occupied(weapon.WeaponContainerSlotId) ||
                _mountAppearance.TryGetData(uid,DropshipWeaponVisuals.Sprite,out string? weaponArt) && !string.IsNullOrEmpty(weaponArt))
                return false;
            foreach (var slot in weapon.GetAmmoSlots())
                if (Occupied(slot))
                    return false;
        }
        // CMU14 - empty dropship engine socket.
        else if (model.ReferencePrototype == "RMCEngineAttachmentPoint")
        {
            if (!HasComp<DropshipEnginePointComponent>(uid) ||
                !_sprites.LayerMapTryGet((uid, sprite), DropshipPointVisualsLayers.AttachmentBase, out var basis, false) ||
                !_sprites.LayerMapTryGet((uid, sprite), DropshipPointVisualsLayers.AttachedUtility, out var attached, false) ||
                !_sprites.TryGetLayer((uid, sprite), basis, out var baseLayer, false) || !baseLayer.Visible ||
                !_sprites.TryGetLayer((uid, sprite), attached, out var utilityLayer, false) || utilityLayer.Visible)
                return false;
            if (TryComp<ContainerManagerComponent>(uid, out var manager))
            {
                foreach (var container in _containers.GetAllContainers(uid, manager))
                    if (container.Count != 0 || container.PvsDetachedEntities.Count != 0)
                        return false;
            }
        }
        else if (!TryComp<DropshipElectronicSystemPointComponent>(uid,out var electronic) || Occupied(electronic.ContainerId) ||
                 _mountAppearance.TryGetData(uid,DropshipUtilityVisuals.Sprite,out string? utilityArt) && !string.IsNullOrEmpty(utilityArt))
            return false;
        var visible = 0;
        foreach (var entry in sprite.AllLayers)
        {
            if (!entry.Visible || !entry.RsiState.IsValid && entry.Texture == null)
                continue;
            if (entry is not SpriteComponent.Layer layer || layer.State.Name != model.ReferenceState ||
                !CMU3DSourceReference.Matches(layer.ActualRsi?.Path.ToString(),model.ReferenceRsi) ||
                layer.Scale != Vector2.One || layer.Offset != Vector2.Zero || layer.Rotation != Angle.Zero ||
                layer.DirOffset != SpriteComponent.DirectionOffset.None || layer.CopyToShaderParameters != null ||
                layer.Color != Color.White || layer.ShaderPrototype != null ||
                layer.Shader != null || layer.Texture != null || layer.AnimationFrame != 0 || layer.ActualState?.DelayCount != 1)
                return false;
            visible++;
        }
        // CMU14 - empty dropship engine socket.
        return model.ReferencePrototype == "RMCEngineAttachmentPoint" ? visible == 1 : visible > 0;
    }

    private bool UtilityMountEmpty(EntityUid uid, SpriteComponent sprite)
    {
        var source = MetaData(uid).EntityPrototype?.ID;
        if (source != "RMCUtilityAttachmentPoint" && !IsMohawkModule(source) ||
            !TryComp<DropshipUtilityPointComponent>(uid, out var point) ||
            point.UtilitySlotId != "rmc_dropship_utility_point_container_slot" ||
            !TryComp<DropshipPointVisualsComponent>(uid, out var visuals) || visuals.SpriteOverrides.Count != 0 ||
            !TryComp<AppearanceComponent>(uid, out var appearance) ||
            !sprite.Visible || sprite.Color != Color.White || sprite.Offset != Vector2.Zero ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero || _sprites.GetPostShaders(sprite).Count > 0 ||
            _containers.TryGetContainer(uid, point.UtilitySlotId, out var slot) &&
                (slot.Count != 0 || slot.PvsDetachedEntities.Count != 0))
            return false;
        var hasArt = _mountAppearance.TryGetData(uid, DropshipUtilityVisuals.Sprite, out object? art, appearance);
        var hasState = _mountAppearance.TryGetData(uid, DropshipUtilityVisuals.State, out object? state, appearance);
        if (hasArt != hasState || hasArt && (art is not "" || state is not ""))
            return false;
        if (!_sprites.LayerMapTryGet((uid, sprite), DropshipPointVisualsLayers.AttachmentBase, out var basis, false) ||
            !_sprites.LayerMapTryGet((uid, sprite), DropshipPointVisualsLayers.AttachedUtility, out var utility, false) ||
            basis == utility || !_sprites.TryGetLayer((uid, sprite), basis, out var baseLayer, false) ||
            !_sprites.TryGetLayer((uid, sprite), utility, out var attachedLayer, false) ||
            !baseLayer.Visible || !UtilityBaseLayer(baseLayer) || attachedLayer.Visible == hasArt ||
            attachedLayer.Visible && !UtilityBaseLayer(attachedLayer))
            return false;
        foreach (var layer in sprite.AllLayers)
            if (layer.Visible && layer != baseLayer && layer != attachedLayer)
                return false;
        return true;
    }

    private static bool IsMohawkModule(string? source) =>
        source is "CMUMohawkInternalModulePort" or "CMUMohawkInternalModuleStarboard" or "CMUMohawkInternalModuleAft";

    private void ShareMohawkVentGrilles()
    {
        HashSet<(EntityUid Parent, CMU3DSceneBox Box)>? grille = null;
        foreach (var uid in _pendingEmptyMounts)
        {
            if (TerminatingOrDeleted(uid) || !IsMohawkModule(MetaData(uid).EntityPrototype?.ID))
                continue;
            foreach (var box in _boxes)
                if (box.Source == uid)
                    (grille ??= []).Add((Transform(uid).ParentUid, box with { Source = null }));
        }
        if (grille == null)
            return;
        var vents = new HashSet<EntityUid>();
        foreach (var row in _ordered)
            if (!TerminatingOrDeleted(row.Uid) && row.Meta.EntityPrototype?.ID == "CMULifeSupportVent")
                vents.Add(row.Uid);
        _boxes.RemoveAll(box => box.Source is {} uid && vents.Contains(uid) &&
            grille.Contains((Transform(uid).ParentUid, box with { Source = null })));
    }

    private static bool UtilityBaseLayer(SpriteComponent.Layer layer)
    {
        var info = ChargerSnapshot(layer);
        return info.Rsi?.TrimStart('/') == "Textures/_RMC14/Structures/Machines/dropship_attachment_points.rsi" &&
               info.State == "equip_base" && info.IdentityTransform && info.Color == Color.White &&
               !info.Unshaded && info.FrameCount == 1 && info.Frame == 0;
    }
}
