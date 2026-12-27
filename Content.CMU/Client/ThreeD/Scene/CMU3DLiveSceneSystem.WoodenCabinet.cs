using System.Numerics;
using Content.Client.Lock.Visualizers;
using Content.Shared.Storage.Components;
using Content.Client.Storage.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal static bool CoffinCase(string modelId) =>
        modelId is "CMU3DMapCMCoffin" or "CMU3DMapCMCoffinMarine" or "CMU3DMapCMCoffinPred";

    internal static bool BurialGrave(string modelId) => modelId is "CMU3DPlanetStoneGrave" or "CMU3DPlanetWoodenGrave";

    private static bool LockableCrate(string modelId) =>
        modelId is "CMU3DMapStorageCrateSecure_Basic" or "CMU3DMapStorageCrateSecureWeYa" or "CMU3DMapStorageCrateSecureHydro"
            or "CMU3DMapStorageCrateExoticSeeds";

    internal static bool StorageCrate(string modelId) =>
        LockableCrate(modelId) || modelId is "CMU3DMapStorageCrateLivestock" or "CMU3DMapStorageCrateSeeds" ||
        modelId is "CMU3DMapStorageCrateDelivery" or "CMU3DMapStorageCrateConstruction" or "CMU3DMapStorageCrateScience"
            or "CMU3DMapStorageCrateHydro" or "CMU3DMapStorageCratePlastic"
            or "CMU3DMapStorageCrateMedical" or "CMU3DMapStorageCrateOxygen"
            or "CMU3DMapStorageCrateRadioactive"
            or "CMU3DMapStorageCrateGeneric" or "CMU3DMapStorageCrateFreezer"
            or "CMU3DMapStorageCrateAmmo_Alt" or "CMU3DMapStorageCrateAmmo_Alt2";

    internal bool TryWoodenCabinet(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        // Grave markers and lockable crates use the first, unkeyed sprite layer for their base.
        var bodyIndex = 0;
        if (!sprite.Visible || !sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.Color != Color.White || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !BurialGrave(model.ID) && !LockableCrate(model.ID) && model.ID != "CMU3DMapStorageCrateLivestock" &&
            !_sprites.LayerMapTryGet((uid, sprite), StorageVisualLayers.Base, out bodyIndex, false) ||
            !_sprites.LayerMapTryGet((uid, sprite), StorageVisualLayers.Door, out var doorIndex, false) ||
            bodyIndex >= doorIndex || !_sprites.TryGetLayer((uid, sprite), bodyIndex, out var body, false) ||
            !_sprites.TryGetLayer((uid, sprite), doorIndex, out var door, false))
            return false;

        bool Source(SpriteComponent.Layer layer, bool unshaded) =>
            ((ISpriteLayer) layer).ActualRsi is { } rsi && CMU3DSourceReference.Matches(rsi.Path.ToString(), model.ReferenceRsi) &&
            layer.ActualState is { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } && layer.AnimationFrame == 0 &&
            layer.Color == Color.White && layer.Offset == Vector2.Zero && layer.Scale == Vector2.One && layer.Rotation == Angle.Zero &&
            layer.Texture == null && layer.DirOffset == SpriteComponent.DirectionOffset.None && layer.CopyToShaderParameters == null &&
            (unshaded ? layer.ShaderPrototype == "unshaded" : layer.Shader == null && layer.ShaderPrototype == null);

        if (model.ID == "CMU3DMapSealedCaseDense")
        {
            // Opening removes the whole case. The intact shell has a fixed
            // second layer, with no open-door state on the source sheet.
            if (!body.Visible || body.State.Name != "base" || !Source(body, false) ||
                !door.Visible || door.State.Name != "closed" || !Source(door, false))
                return false;
            foreach (var layer in sprite.AllLayers)
                if (layer.Visible && layer != body && layer != door)
                    return false;
            return CMU3DSpriteAppearance.TryParts(model, Snapshot(body), sprite.Offset, sprite.Scale,
                (float) sprite.Rotation.Theta, 1, 1, false, out parts, out key);
        }
        var state = door.State.Name;
        var fridge = model.ID is "CMU3DHunterRefrigerator" or "CMU3DHunterRefrigeratorRaisedDeck";
        if (fridge || model.ID.StartsWith("CMU3DHunterStorageCloset",StringComparison.Ordinal))
        {
            var expectedDoor = fridge ? state is "fridge1" or "fridgeopen" : state is "closed" or "open";
            if (!door.Visible || !expectedDoor || !Source(door,false) ||
                body.Visible && (body.State.Name != state || !Source(body,false)))
                return false;
            foreach (var overlay in sprite.AllLayers)
            {
                if (overlay.Visible && overlay != door && overlay != body &&
                    (overlay is not SpriteComponent.Layer actual || actual.State.Name != state || !Source(actual,false)))
                    return false;
            }
            return CMU3DSpriteAppearance.TryParts(model,Snapshot(door),sprite.Offset,sprite.Scale,
                (float)sprite.Rotation.Theta,1,1,false,out parts,out key);
        }
        var salvage = model.ID == "CMU3DMapSalvageLocker";
        var baseState = salvage ? "mining" : CoffinCase(model.ID) ? "closed" : "base";
        var closedState = salvage ? "mining_door" : "closed";
        var openState = salvage ? "mining_open" : "open";
        if (model.ID is "CMU3DMapSteelClosetLockerSteel" or "CMU3DMapSteelClosetLockerSyndicate" or
            "CMU3DMapSteelClosetWardrobeMixed")
        {
            baseState = model.ID switch
            {
                "CMU3DMapSteelClosetLockerSteel" => "secure",
                "CMU3DMapSteelClosetLockerSyndicate" => "syndicate",
                _ => "generic",
            };
            closedState = baseState == "generic" ? "mixed_door" : baseState + "_door";
            openState = baseState + "_open";
        }
        if (StockLockerStates.TryGetValue(model.ID, out var stock))
        {
            baseState = stock.Base;
            closedState = stock.Door;
            openState = baseState + "_open";
        }
        if (!body.Visible || !door.Visible || body.State.Name != baseState || state != closedState && state != openState ||
            !Source(body, false) || !Source(door, false))
            return false;
        SpriteComponent.Layer? indicator = null;
        if (stock.Secure || salvage || model.ID == "CMU3DMapSteelClosetLockerSteel" || LockableCrate(model.ID) || model.ID.StartsWith("CMU3DMapStaffLocker", StringComparison.Ordinal) || model.ID.StartsWith("CMU3DShipLocker", StringComparison.Ordinal) || model.ID is "CMU3DMapLockableWoodenCabinet" or "CMU3DMapEngineeringLocker" or "CMU3DMapHydroResearchLocker" or "CMU3DMapTSEPALocker")
        {
            if (!_sprites.LayerMapTryGet((uid, sprite), LockVisualLayers.Lock, out var lockIndex, false) ||
                lockIndex <= doorIndex || !_sprites.TryGetLayer((uid, sprite), lockIndex, out indicator, false) ||
                indicator.Visible != (state == closedState))
                return false;
            if (indicator.Visible)
            {
                if (!Source(indicator, true) || indicator.State.Name is not ("locked" or "unlocked"))
                    return false;
                state = indicator.State.Name;
            }
        }
        foreach (var layer in sprite.AllLayers)
            if (layer.Visible && layer != body && layer != door && layer != indicator)
                return false;
        var offset = sprite.Offset;
        if (model.ID == "CMU3DMapWardrobeBombsuit" && float.IsFinite(offset.X) && float.IsFinite(offset.Y) &&
            MathF.Abs(offset.X) <= 32 && MathF.Abs(offset.Y) <= 32)
            offset = Vector2.Zero; // Scene placement applies this noRot sprite's planar offset.
        return CMU3DSpriteAppearance.TryParts(model, Snapshot(door) with { State = state }, offset, sprite.Scale,
            (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }

    private bool TryBookcase(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.NoRotation || !sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.Color != Color.White || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !TryComp<StorageFillVisualizerComponent>(uid, out var visual) ||
            visual.FillBaseName != "book" || visual.MaxFillLevels != 21 ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var body, false) ||
            !_sprites.TryGetLayer((uid, sprite), 1, out var empty, false) ||
            !_sprites.LayerMapTryGet((uid, sprite), StorageFillLayers.Fill, out var index, false) || index != 2 ||
            !_sprites.TryGetLayer((uid, sprite), index, out var fill, false))
            return false;

        bool Stock(SpriteComponent.Layer layer) =>
            ((ISpriteLayer) layer).ActualRsi is { } rsi && CMU3DSourceReference.Matches(rsi.Path.ToString(), model.ReferenceRsi) &&
            layer.ActualState is { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } && layer.AnimationFrame == 0 &&
            layer.Color == Color.White && layer.Offset == Vector2.Zero && layer.Scale == Vector2.One && layer.Rotation == Angle.Zero &&
            layer.Texture == null && layer.DirOffset == SpriteComponent.DirectionOffset.None && layer.CopyToShaderParameters == null &&
            layer.Shader == null && layer.ShaderPrototype == null;

        if (!body.Visible || body.State.Name != "base" || !Stock(body) ||
            !empty.Visible || empty.State.Name != "book-0" || !Stock(empty))
            return false;
        foreach (var layer in sprite.AllLayers)
            if (layer.Visible && layer != body && layer != empty && layer != fill)
                return false;
        // The mapped slot starts blank until StorageFillVisualizer receives FillLevel.
        var blank = !fill.Visible || string.IsNullOrEmpty(fill.State.Name) && fill.Texture == null;
        var active = blank ? empty : fill;
        if (!Stock(active) || !CMU3DSpriteAppearance.TryParts(model, Snapshot(active), sprite.Offset, sprite.Scale,
                (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key))
            return false;
        if (active.State.Name != "book-0")
            parts = [..model.Parts, ..parts];
        return true;
    }

    private void FitBookcaseRow(EntityUid uid, Vector2 pivot)
    {
        // The Hybrisa wall's trim extends .04 tile beyond its cell. Move
        // both adjoining cases together only when the far end is clear.
        var parent = Transform(uid).ParentUid;
        EntityUid? next = null;
        var trim = false;
        foreach (var (other, site) in _hatSites)
        {
            if (Transform(other).ParentUid != parent || _surfaceMountFallbacks.Contains(other))
                continue;
            var delta = site.Pivot - pivot;
            if (delta == Vector2.UnitX * 2)
                return;
            if (site.Exact && site.Model == "CMU3DHybrisaWall" && delta == -Vector2.UnitX)
                trim = true;
            if (site.Exact && site.Model == "CMU3DMapBookcase" && delta == Vector2.UnitX)
                next = other;
        }
        if (trim && next is { } right)
            _surfaceOffsets[uid] = _surfaceOffsets[right] = new Vector3(.042f, 0, 0);
    }

    private void SeatSteelLockers()
    {
        foreach (var (uid, locker) in _hatSites)
        {
            if (locker.Exact && locker.Model == "CMU3DMapBookcase" && !_surfaceMountFallbacks.Contains(uid))
                FitBookcaseRow(uid, locker.Pivot);
            if (!locker.Exact || locker.Model != "CMU3DMapSteelClosetLockerSteel")
                continue;
            foreach (var (other, vent) in _hatSites)
            {
                if (!vent.Exact || vent.Model != "CMU3DFloorVentPumpWest" || vent.Pivot != locker.Pivot ||
                    Transform(uid).ParentUid != Transform(other).ParentUid || _surfaceMountFallbacks.Contains(other))
                    continue;
                var high = 0f;
                foreach (var box in _boxes)
                    if (box.Source == other)
                        high = MathF.Max(high, box.Center.Z + box.HalfSize.Z);
                if (high > 0 && high < .2f)
                    _surfaceOffsets[uid] = new Vector3(0, 0, high + .002f);
                break;
            }
        }
    }
}
