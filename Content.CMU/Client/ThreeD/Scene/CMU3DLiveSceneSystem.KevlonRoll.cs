using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DSceneCatalog
{
    internal const string RollRsi = "CMU14/HunterShip/obj/structures/props/ice_colony/props.rsi";

    internal CMU3DSceneMatch? KevlonRoll(CMU3DSceneMatch? match, string? prototype, SpriteComponent sprite)
    {
        if (match is not { Exact: true } stack || stack.Model.ID != "CMU3DMapCrateSheetPlasteel" ||
            prototype != "CMSheetPlasteel1" || sprite.EnableDirectionOverride ||
            !CMU3DSourceReference.Matches(sprite.BaseRSI?.Path.ToString(),RollRsi) ||
            !_models.TryGetValue("CMU3DMapKevlonRollSouth",out var roll))
            return match;
        var count = 0;
        foreach (var layer in sprite.AllLayers)
        {
            count++;
            if (!layer.Visible || layer.RsiState.Name != "kevlon_roll")
                return match;
        }
        return count==1 ? stack with { Model=roll } : match;
    }
}

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly Dictionary<(EntityUid Parent, string Wall),List<CMU3DSceneSurface>> _wallCrowns = [];

    internal void CollectWallCrown(EntityUid wall, string model, Vector2 position, float yaw, IReadOnlyList<CMU3DModelPart> parts)
    {
        var key = (Transform(wall).ParentUid, model);
        if (!_wallCrowns.TryGetValue(key, out var surfaces))
            _wallCrowns[key] = surfaces = [];
        foreach (var part in parts)
        {
            if (part.Label == "department wall top cap" || part.Label.EndsWith(" connected crown", StringComparison.Ordinal))
                surfaces.Add(new(wall, position, yaw, part.Min, part.Max));
        }
    }

    internal float WallCrownHeight(EntityUid uid, CMU3DModelPrototype model, Vector2 position, float yaw)
    {
        var wall = model.ID == "CMU3DMapRMCHazardVestBlack" ? "CMU3DHybrisaRibbedWall" : "CMU3DShivaFabStructuralWall";
        return _wallCrowns.TryGetValue((Transform(uid).ParentUid, wall), out var surfaces)
            ? CMU3DScenePlacement.Offset(model, uid, position, surfaces, yaw)
            : 0;
    }
}
