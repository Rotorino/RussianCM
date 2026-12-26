using System;
using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private static readonly ProtoId<CMU3DModelPrototype> HunterOxygenPort = "CMU3DHunterOxygenPort";
    private const string HunterCornerPlinth = "CMU3DGalleryCMUHunterShipPlacedCMUYautjaStructureSarcophagusAncientCoffinBaseSouthOffset15x1";

    private CMU3DSceneMatch? HunterLoadoutBank(EntityUid uid, SpriteComponent sprite, string prototype)
    {
        var width = sprite.Offset.X switch { .5f => 2, 1.5f => 4, 2f => 5, _ => 0 };
        var transform = Transform(uid);
        if (width == 0 || sprite.Offset.Y != .5f || transform.GridUid is not { } gridId ||
            !TryComp<MapGridComponent>(gridId, out var grid) || !sprite.Visible ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var face, false) ||
            !face.Visible || face.State.Name != "pred_vendor_merged")
            return null;

        var origin = _transform.GetWorldPosition(transform);
        for (var column = 0; column < width; column++)
        {
            var position = origin + new Vector2(column, 0);
            var tile = _map.TileIndicesFor(gridId, grid, new MapCoordinates(position, transform.MapID));
            var grate = false;
            foreach (var other in _map.GetAnchoredEntities(gridId, grid, tile))
            {
                if (MetaData(other).EntityPrototype?.ID == "CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterGrateAlphaSouth" &&
                    !TerminatingOrDeleted(other) && _transform.GetWorldPosition(other) == position &&
                    TryComp<SpriteComponent>(other, out var floor) && floor.Visible && floor.Color.A > 0 &&
                    floor.AllLayers.Any(layer => layer.Visible && layer.RsiState.Name == "hunter_grate_alpha"))
                    grate = true;
            }
            if (grate != (width == 4 && column is 1 or 2))
                return null;
        }
        var id = width == 4 ? "CMU3DHunterLoadoutBank4Grate" : $"CMU3DHunterLoadoutBank{width}";
        return _prototypes.TryIndex<CMU3DModelPrototype>(id, out var model)
            ? new CMU3DSceneMatch(model, true, prototype) : null;
    }

    private bool HunterScreenMissingHull(EntityUid uid, string id)
    {
        if (id is not ("CMU3DHunterHullSupplyTerminal" or "CMU3DHunterHullSmallMonitor" or "CMU3DHunterLowerOverwatch") &&
            id is not ("CMU3DHunterSideMonitorEast" or "CMU3DHunterSideMonitorWest") &&
            !id.StartsWith("CMU3DHunterSideTerminal", StringComparison.Ordinal) &&
            !id.StartsWith("CMU3DHunterPodControl", StringComparison.Ordinal) &&
            !id.StartsWith("CMU3DHunterGroupMonitor", StringComparison.Ordinal) &&
            !id.StartsWith("CMU3DHunterGroupTerminal", StringComparison.Ordinal) &&
            !id.StartsWith("CMU3DHunterCrewHull", StringComparison.Ordinal))
            return false;
        var delta = id switch
        {
            _ when id.StartsWith("CMU3DHunterSideTerminalEast", StringComparison.Ordinal) => Vector2.UnitX,
            _ when id.StartsWith("CMU3DHunterSideTerminalWest", StringComparison.Ordinal) => -Vector2.UnitX,
            "CMU3DHunterPodControl23x0" or "CMU3DHunterPodControl24x0" => Vector2.UnitX,
            "CMU3DHunterPodControlNeg20x0" or "CMU3DHunterPodControlNeg24x0" => -Vector2.UnitX,
            "CMU3DHunterSideMonitorEast" => Vector2.UnitX,
            "CMU3DHunterSideMonitorWest" => -Vector2.UnitX,
            "CMU3DHunterGroupMonitorNeg16x23" => new Vector2(-1, 1),
            "CMU3DHunterCrewHull26x27" => Vector2.One,
            _ => Vector2.UnitY,
        };
        return !HasHunterHullAt(uid, delta, true);
    }

    private bool HasHunterHullAt(EntityUid uid, Vector2 delta, bool allowInnerAndReinforced)
    {
        var xform = Transform(uid);
        if (xform.GridUid is not { } gridUid || !TryComp<MapGridComponent>(gridUid, out var grid))
            return false;
        var target = _transform.GetWorldPosition(xform) + delta;
        var tile = _map.TileIndicesFor(gridUid, grid, new MapCoordinates(target, xform.MapID));
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile))
        {
            var id = MetaData(other).EntityPrototype?.ID;
            if (TerminatingOrDeleted(other) || !(id == "CMUHunterShipWallTurfClosedWallHuntershipHunterBase" ||
                allowInnerAndReinforced && id is ("CMUHunterShipWallTurfClosedWallHuntershipInnerhullHunterBase" or "CMUHunterShipWallTurfClosedWallHuntershipReinforcedHunterBase")) ||
                Transform(other).ParentUid != xform.ParentUid || Vector2.DistanceSquared(_transform.GetWorldPosition(other),target) > 1e-10f ||
                !TryComp<SpriteComponent>(other, out var sprite) || !sprite.Visible || sprite.Color.A == 0)
                continue;
            return true;
        }
        return false;
    }

    private CMU3DSceneMatch FitHunterPlinthCorner(EntityUid uid, CMU3DSceneMatch original) =>
        HasHunterHullAt(uid, -Vector2.One, false) &&
        _prototypes.TryIndex<CMU3DModelPrototype>(HunterCornerPlinth+"HullCorner", out var fitted)
            ? original with { Model = fitted } : original;

    private CMU3DSceneMatch FitHunterWindowScreen(EntityUid uid, CMU3DSceneMatch original)
    {
        var xform = Transform(uid);
        if (xform.GridUid is not { } gridUid || !TryComp<MapGridComponent>(gridUid, out var grid))
            return original;
        var tile = _map.TileIndicesFor(gridUid, grid, xform.Coordinates);
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile))
        {
            if (TerminatingOrDeleted(other) || Transform(other).Coordinates != xform.Coordinates ||
                MetaData(other).EntityPrototype?.ID != "CMUHunterShipObjStructureWindowReinforcedToughenedRwindowEast" ||
                !TryComp<SpriteComponent>(other, out var sprite) || !sprite.Visible || sprite.Color.A == 0)
                continue;
            if (_prototypes.TryIndex<CMU3DModelPrototype>(original.Model.ID + "Glass", out var fitted))
                return original with { Model = fitted };
        }
        return original;
    }

    private CMU3DSceneMatch FitHunterFurnitureFeet(EntityUid uid, CMU3DSceneMatch original)
    {
        if (original.Model.ID == "CMU3DShipColMarTechMedical" && !Transform(uid).Anchored)
        {
            var position = Transform(uid).LocalPosition;
            var delta = new Vector2(MathF.Floor(position.X) + .5f, MathF.Floor(position.Y) + .5f) - position;
            if (Vector2.DistanceSquared(delta, new Vector2(.15f, -.25f)) < 1e-10f &&
                HasHunterDeck(uid, "CMMedilinkSupplyPort", tileCenter: true, state: "medlink_green_clamped") &&
                _prototypes.TryIndex<CMU3DModelPrototype>(original.Model.ID + "Inset", out var inset))
                return original with { Model = inset };
        }
        var (deck, state) = original.Model.ID switch
        {
            "CMU3DHunterStorageClosetDouble0x0" when HasHunterDeck(uid,
                "CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile5East", state: "hunter_tile_5") =>
                ("CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile5East", "hunter_tile_5"),
            "CMU3DHunterStorageClosetDouble0x0" =>
                ("CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile6South", "hunter_tile_6"),
            var id when id.StartsWith("CMU3DHunterKitchen", StringComparison.Ordinal) =>
                ("CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterGrateNorth", "hunter_grate"),
            "CMU3DHunterBookcase" => ("CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile5East", "hunter_tile_5"),
            "CMU3DHunterShuttleDesk" => ("CMUYautjaStructureHunterFloorsHunterTile2West", "hunter_tile_2"),
            "CMU3DShipColMarTechMedical" => ("CMMedilinkSupplyPort", "medlink_green_clamped"),
            "CMU3DShipColMarTechWardrobe" => ("RMCCarpetBeige1", "bcarpet01"),
            "CMU3DHunterExhibitVatSouth" or "CMU3DHunterTankWater" or "CMU3DHunterApplianceCMAutolatheAutolatheSouth" => ("CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterGrateAlphaSouth", "hunter_grate_alpha"),
            "CMU3DHunterOxygenOffset" => ("CMUHunterShipPlacedGasPortMapConnectorNorth", "map_connector"),
            "CMU3DHunterRefrigerator" or "CMU3DHunterApplianceRecyclerGrinderSouthOffsetNeg2x3" => ("CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterGrateNorth", "hunter_grate"),
            "CMU3DHunterOffsetBedEast" or "CMU3DHunterOffsetBedWest" or "CMU3DHunterBurialCase" =>
                ("CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile6North", "hunter_tile_6"),
            _ => ("CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile2South", "hunter_tile_2"),
        };
        return HasHunterDeck(uid, deck, state: state) && _prototypes.TryIndex<CMU3DModelPrototype>(original.Model.ID+"RaisedDeck", out var fitted)
            ? original with { Model = fitted } : original;
    }

    private bool HasHunterDeck(EntityUid uid, string deck, bool tileCenter = false, string state = "hunter_tile_2")
    {
        var xform = Transform(uid);
        if (xform.GridUid is not { } gridUid || !TryComp<MapGridComponent>(gridUid, out var grid))
            return false;
        var tile = _map.TileIndicesFor(gridUid, grid, xform.Coordinates);
        var deckCoordinates = tileCenter
            ? new EntityCoordinates(gridUid, new Vector2(tile.X + .5f, tile.Y + .5f) * grid.TileSize)
            : xform.Coordinates;
        foreach (var other in _map.GetAnchoredEntities(gridUid, grid, tile))
        {
            if (MetaData(other).EntityPrototype?.ID != deck ||
                Transform(other).Coordinates != deckCoordinates || !TryComp<SpriteComponent>(other, out var sprite) ||
                !sprite.Visible || !sprite.AllLayers.Any(layer => layer.Visible && layer.RsiState.IsValid &&
                    layer.RsiState.Name == state))
                continue;
            if (state == "map_connector" &&
                (!_prototypes.TryIndex(HunterOxygenPort, out var port) ||
                 !TrySpriteParts(sprite, port, out _, out _)))
                continue;
            return true;
        }
        return false;
    }
}
