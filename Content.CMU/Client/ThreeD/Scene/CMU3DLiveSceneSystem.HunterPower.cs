using System.Numerics;
using Content.Client.Power.SMES;
using Content.Client.Wires.Visualizers;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private EntityUid? HunterMachineAt(EntityUid uid, string prototype, Vector2 offset)
    {
        var xform = Transform(uid);
        if (xform.GridUid is not {} gridId || xform.ParentUid != gridId || !TryComp<MapGridComponent>(gridId, out var grid))
            return null;
        var location = new EntityCoordinates(gridId, xform.LocalPosition + offset);
        var tile = _map.TileIndicesFor(gridId, grid, location);
        foreach (var other in _map.GetAnchoredEntities(gridId, grid, tile))
        {
            if (!TerminatingOrDeleted(other) && Transform(other).Coordinates == location &&
                MetaData(other).EntityPrototype?.ID == prototype &&
                TryComp<SpriteComponent>(other, out var sprite) && sprite.Visible && sprite.Color.A > 0)
                return other;
        }
        return null;
    }

    private CMU3DSceneMatch FitHunterGlobe(EntityUid uid, CMU3DSceneMatch original)
    {
        const string prefix = "CMUHunterShipPlacedObjStructurePropIceColonyTigerRug";
        var left = HunterMachineAt(uid, prefix + "PlainNorthOffset22x12", -Vector2.UnitX) != null;
        var white = HunterMachineAt(uid, prefix + "WhiteWestOffset13x7", -Vector2.UnitX) != null;
        var right = HunterMachineAt(uid, prefix + "PlainWestOffsetNeg7x13", Vector2.UnitX) != null;
        if (right == (left || white))
            return original;

        var suffix = right ? "EastPlain" : left && white ? "WestPair" : left ? "WestPlain" : "WestWhite";
        return _prototypes.TryIndex<CMU3DModelPrototype>(original.Model.ID + suffix, out var fitted)
            ? original with { Model = fitted } : original;
    }

    private bool HunterTransformerSupported(EntityUid uid)
    {
        bool HasRow(string prototype, Vector2 offset) => HunterMachineAt(uid, prototype, offset) != null ||
            HunterMachineAt(uid, prototype, offset + Vector2.UnitX) != null;
        return HasRow("CMUHunterShipObjStructureShuttleEngineHeaterHeaterSouth", Vector2.Zero) &&
               HasRow("CMUHunterShipObjStructureShuttleEngineRouterRouterSouth", Vector2.UnitY);
    }

    private bool HunterGeneratorVentSupported(EntityUid uid, string model)
    {
        if (model is "CMU3DHunterGeneratorVentForwardLeft" or "CMU3DHunterGeneratorVentForwardRight")
            return HunterMachineAt(uid, "CMUHunterShipObjStructureShuttleEngineRouterRouterSouth", -Vector2.UnitY) != null;
        var offset = model == "CMU3DHunterGeneratorVentRearRight" ? -Vector2.UnitX : Vector2.Zero;
        return HunterMachineAt(uid, "CMUHunterShipPlacedObjStructurePropPowerTransformerTransformerSouthOffset16x16", offset) is {} casing &&
               HunterTransformerSupported(casing);
    }

    private CMU3DSceneMatch FitHunterBayGlass(EntityUid uid, CMU3DSceneMatch original)
    {
        const string pane = "CMUHunterShipObjStructureWindowReinforcedToughenedRwindow";
        const string wire = "CMUHunterShipPlacedCableTerminalTermSouthOffset";
        bool Present(string id) => HunterMachineAt(uid, id, Vector2.Zero) != null;
        if (!Transform(uid).Anchored || !Present("CMUHunterShipObjStructureShuttleEngineRouterRouterSouth") ||
            !Present(pane + "South"))
            return original;

        var east = Present(pane + "East");
        var west = Present(pane + "West");
        var left = Present(wire + "Neg3x0");
        var right = Present(wire + "3x0");
        if ((east || west) == (left || right) || east && west || left && right)
            return original;
        var suffix = east || west ? "OxygenBay" : "CableBay";
        return _prototypes.TryIndex<CMU3DModelPrototype>(original.Model.ID + suffix, out var fitted)
            ? original with { Model = fitted } : original;
    }

    private CMU3DSceneMatch FitHunterPowerArrow(EntityUid uid, CMU3DSceneMatch original)
    {
        const string prefix = "CMU3DHunterLightCMUHunterShipPlacedObjEffectHunterRuneStripesArrowStripesArrowNorthOffset";
        var cable = original.Model.ID switch
        {
            prefix + "3xNeg4" => "CMUHunterShipPlacedCableTerminalTermNorthOffset3x0",
            prefix + "Neg2xNeg4" => "CMUHunterShipPlacedCableTerminalTermNorthOffsetNeg3x0",
            _ => null,
        };
        return cable != null && HasHunterDeck(uid, cable, state: "term") &&
               _prototypes.TryIndex<CMU3DModelPrototype>(original.Model.ID + "OnSocket", out var fitted)
            ? original with { Model = fitted } : original;
    }

    private bool TryHunterCooling(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || !sprite.NoRotation || !sprite.EnableDirectionOverride || sprite.SnapCardinals ||
            sprite.DirectionOverride != (model.ReferenceDirection == 2 ? Direction.East : Direction.West) ||
            sprite.Color != Color.White || !sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            !_sprites.LayerMapTryGet((uid, sprite), Content.Client.Atmos.EntitySystems.PipeVisualLayers.Pipe, out var pipe, false) ||
            pipe != 1 || !_sprites.LayerMapTryGet((uid, sprite), WiresVisualLayers.MaintenancePanel, out var panel, false) ||
            panel != 2)
            return false;
        // Every pipe pixel is already painted in the saved case. The open panel repeats the entire case.
        SpriteComponent.Layer? face = null;
        var index = 0;
        foreach (var candidate in sprite.AllLayers)
        {
            if (candidate is not SpriteComponent.Layer layer || index > 2 || index == 0 && !layer.Visible)
                return false;
            if (layer.Visible)
            {
                var rsi = index == 1 ? "Structures/Piping/Atmospherics/thermomachine.rsi" : model.ReferenceRsi;
                if (layer.State.Name != (index == 1 ? "pipe" : "freezer_0") || layer.Color != Color.White ||
                    layer.ActualState is not { RsiDirections: RsiDirectionType.Dir4, DelayCount: 1 } ||
                    layer.Scale != Vector2.One || layer.Offset != Vector2.Zero || layer.Rotation != Angle.Zero ||
                    layer.DirOffset != SpriteComponent.DirectionOffset.None || layer.Texture != null ||
                    layer.ShaderPrototype != null || layer.Shader != null || layer.CopyToShaderParameters != null ||
                    !CMU3DSourceReference.Matches(((ISpriteLayer)layer).ActualRsi?.Path.ToString(), rsi))
                    return false;
                face ??= layer;
            }
            index++;
        }
        return face != null && index == 3 && CMU3DSpriteAppearance.TryParts(model, Snapshot(face), sprite.Offset,
            sprite.Scale, (float)sprite.Rotation.Theta, 4, 1, false, out parts, out key);
    }

    private bool TryHunterPowerCabinet(EntityUid uid,SpriteComponent sprite,CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts,out string key)
    {
        parts = [];
        key = string.Empty;
        if (!TryComp<SmesComponent>(uid,out var smes) || !smes.StaticOverlayStates ||
            !sprite.Visible || !sprite.NoRotation || !sprite.EnableDirectionOverride || sprite.DirectionOverride!=Direction.South ||
            sprite.SnapCardinals || sprite.Color!=Color.White || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count!=0 ||
            !_sprites.LayerMapTryGet((uid,sprite),SmesVisualLayers.Charge,out var charge,false) || charge!=1 ||
            !_sprites.LayerMapTryGet((uid,sprite),SmesVisualLayers.Input,out var input,false) || input!=2 ||
            !_sprites.LayerMapTryGet((uid,sprite),SmesVisualLayers.Output,out var output,false) || output!=3 ||
            !_sprites.LayerMapTryGet((uid,sprite),WiresVisualLayers.MaintenancePanel,out var panel,false) || panel!=4)
            return false;
        var index = 0;
        SpriteComponent.Layer? top = null;
        foreach (var candidate in sprite.AllLayers)
        {
            if (candidate is not SpriteComponent.Layer layer || index>4)
                return false;
            if (layer.Visible)
            {
                if (index is >= 1 and <= 3 || layer.State.Name!="smes" ||
                    layer.ActualState is not { RsiDirections:RsiDirectionType.Dir1, DelayCount:1 } ||
                    layer.Scale!=Vector2.One || layer.Offset!=Vector2.Zero || layer.Rotation!=Angle.Zero ||
                    layer.DirOffset!=SpriteComponent.DirectionOffset.None || layer.Texture!=null ||
                    layer.ShaderPrototype!=null || layer.Shader!=null || layer.CopyToShaderParameters!=null ||
                    !CMU3DSourceReference.Matches(((ISpriteLayer)layer).ActualRsi?.Path.ToString(),model.ReferenceRsi))
                    return false;
                top=layer;
            }
            index++;
        }
        return top!=null && index==5 && CMU3DSpriteAppearance.TryParts(model,Snapshot(top),sprite.Offset,sprite.Scale,
            (float)sprite.Rotation.Theta,1,1,false,out parts,out key);
    }
}
