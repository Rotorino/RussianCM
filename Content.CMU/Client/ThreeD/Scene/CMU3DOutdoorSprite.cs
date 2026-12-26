using Robust.Client.GameObjects;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Sprites whose source systems own animation, smoothing or per-instance replacement art.</summary>
public enum CMU3DOutdoorSprite { None, Fog, Liquid, Chasm, Spiderling, FloraDecal, Glowshroom, Flamingo, GroundEffect, WallStain, HunterGlow, ButcheredRemains, CaveBoardCover, FountainShadow, Streamer, LandingSignDetail }

public static class CMU3DOutdoorAppearance
{
    internal static (int, uint, float, EntityUid) StainDrawOrder(int depth, uint renderOrder,
        float originY, float bottom, EntityUid uid) => (depth, renderOrder, -(originY + bottom), uid);

    public static bool SpriteVisible(SpriteComponent sprite) => sprite.AddToTree && sprite.Color.A > 0;

    private static bool IsStreamer(string? prototype, SpriteComponent sprite) =>
        prototype is ("RMCStreamerPole" or "RMCStreamerPoleOffset1" or "RMCStreamerPoleOffset3" or
            "RMCStreamerOrange" or "RMCStreamerOrangeOffset") &&
        CMU3DSourceReference.Matches(sprite.BaseRSI?.Path.ToString(), "_RMC14/Structures/Furniture/bobda_streamers.rsi");

    public static CMU3DOutdoorSprite ResolveBillboard(string? prototype, SpriteComponent sprite)
    {
        if (IsStreamer(prototype, sprite))
            return CMU3DOutdoorSprite.Streamer;
        // A resolved shard has a model for its selected size. Keep the ground
        // plane for the live sprite when that model cannot be used.
        if (prototype is "RMCShardIce" or "CMShardGlass")
        {
            foreach (var layer in sprite.AllLayers)
                if (layer.Visible && CMU3DSourceReference.Matches(layer.ActualRsi?.Path.ToString(), "_RMC14/Objects/Materials/shards.rsi"))
                    return CMU3DOutdoorSprite.GroundEffect;
        }
        // A saved floor-debris model normally draws as geometry. During a
        // layer mismatch or fade, draw the live sprite at the floor pivot.
        if (prototype is "SalvageSpawnerBookpile" or "SalvageSpawnerFoodstuff" or "SalvageSpawnerGlassBottles" or "SalvageSpawnerTrashbags" &&
            CMU3DSourceReference.Matches(sprite.BaseRSI?.Path.ToString(), "CMU14/N14content/world.rsi"))
            return CMU3DOutdoorSprite.GroundEffect;
        return Resolve(prototype, sprite);
    }

    public static bool RandomSceneryMatches(string prototype, SpriteComponent sprite, CMU3DModelPrototype model)
    {
        if (prototype is not ("CMVinesHeavy" or "CMVinesLight" or "FloraTree" or "FloraTreeLarge" or "FloraTreeSnow" or "FloraTreeConifer" or "ShadowTree" or
            "CMUFloraTree" or "CMUFloraTreeLarge" or "FloraGreyStalagmite" or "FloraRockSolid" or "RMCShardIce" or "CMShardGlass" or
            "SalvageSpawnerBookpile" or "SalvageSpawnerFoodstuff" or "SalvageSpawnerGlassBottles" or "SalvageSpawnerTrashbags" or
            "SalvageSpawnerPots" or "SalvageSpawnerTrashbin" or "DecorBarrels" or "SalvageSpawnerBarrels"))
            return true;
        // The source sprite remains authoritative during replication and fades.
        // Render it directly when an extra layer or tint cannot be expressed by the chosen model.
        if (prototype is ("RMCShardIce" or "CMShardGlass") && sprite.Color != Color.White)
            return false;
        var matched = false;
        foreach (var layer in sprite.AllLayers)
        {
            if (!layer.Visible || layer.Color.A <= 0 || !layer.RsiState.IsValid && layer.Texture == null)
                continue;
            if (matched || layer.Color != Color.White || layer.RsiState.Name != model.ReferenceState ||
                !CMU3DSourceReference.Matches(layer.ActualRsi?.Path.ToString(), model.ReferenceRsi))
                return false;
            matched = true;
        }
        return matched;
    }

    public static CMU3DOutdoorSprite Resolve(string? prototype, SpriteComponent sprite)
    {
        if (sprite.Color.A < 1 && IsStreamer(prototype, sprite))
            return CMU3DOutdoorSprite.Streamer;
        switch (prototype)
        {
            case { } glow when glow.StartsWith("CMUHunterShipPlacedObjEffectHunterGlowingShape", StringComparison.Ordinal) &&
                    CMU3DSourceReference.Matches(sprite.BaseRSI?.Path.ToString(), "CMU14/HunterShip/effects/64x96-hunter_effects.rsi"):
                foreach (var layer in sprite.AllLayers)
                    if (layer is SpriteComponent.Layer actual && layer.Visible && actual.ShaderPrototype == "unshaded")
                        return CMU3DOutdoorSprite.HunterGlow;
                break;
            case "PuddleSmear" or "PuddleBlood" or "PuddleVomit":
                return CMU3DOutdoorSprite.GroundEffect;
            case "CMUYautjaHumanButcheredRemains" or "CMUYautjaXenoButcheredRemains"
                when CMU3DSourceReference.Matches(sprite.BaseRSI?.Path.ToString(), "CMU14/HunterShip/effects/blood.rsi"):
                return CMU3DOutdoorSprite.ButcheredRemains;
            case "RMCWallPropGraffitiTwo" or "RMCWallPropGraffitiThree" or "RMCWallPropGraffitiFour" or
                "RMCWallPropGraffitiFive" or "RMCWallPropGraffitiSeven" or "RMCWallPropDeadPilot" or
                "RMCWallPropBloodWall" or "RMCWallPropBloodWallAlt" or "RMCWallPropBloodWallFloor"
                when CMU3DSourceReference.Matches(sprite.BaseRSI?.Path.ToString(), "_RMC14/Structures/hybrisa_props_decals.rsi"):
                return CMU3DOutdoorSprite.WallStain;
            case { } decal when decal.StartsWith("CMUHunterShip", StringComparison.Ordinal) &&
                decal.Contains("ObjEffectDecal", StringComparison.Ordinal):
                return CMU3DOutdoorSprite.GroundEffect;
            case "RMCGlowshroom" when CMU3DSourceReference.Matches(sprite.BaseRSI?.Path.ToString(), "_RMC14/Structures/glowshroom.rsi"):
                foreach (var layer in sprite.AllLayers)
                    if (layer is SpriteComponent.Layer actual && layer.Visible && layer.RsiState.Name == "glowshroomf" &&
                        actual.ShaderPrototype == "unshaded")
                        return CMU3DOutdoorSprite.Glowshroom;
                break;
            case "RMCPlanter" when CMU3DSourceReference.Matches(sprite.BaseRSI?.Path.ToString(), "CMU14/HunterShip/obj/structures/props/ice_colony/props.rsi"):
                foreach (var layer in sprite.AllLayers)
                    if (layer.Visible && layer.RsiState.Name == "flamingo")
                        return CMU3DOutdoorSprite.Flamingo;
                break;
            case "CMUFogWall45NotCF":
            case "CMUYautjaHuntingGroundPreserveEdge":
            case "RMCFogWallPermanent":
            case "RMCFogWall15":
            case "RMCFogWall25":
            case "CMUFogWallLamentWaterfallMist":
            case "CMUFogWall_distress_inverted30min":
                return CMU3DOutdoorSprite.Fog;
            case "FloorLavaEntity":
            case "FloorWaterEntity":
                return CMU3DOutdoorSprite.Liquid;
            case "FloorChasmEntity":
                return CMU3DOutdoorSprite.Chasm;
            case "SpiderWeb" when CMU3DSourceReference.Matches(sprite.BaseRSI?.Path.ToString() ?? "", "_RMC14/Effects/effects.rsi"):
                foreach (var layer in sprite.AllLayers)
                {
                    if (layer.RsiState.Name == "spiderling")
                        return CMU3DOutdoorSprite.Spiderling;
                }
                break;
        }
        return CMU3DOutdoorSprite.None;
    }
}
