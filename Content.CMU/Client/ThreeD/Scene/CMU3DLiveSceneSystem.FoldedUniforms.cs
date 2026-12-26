using System.Linq;
using System.Numerics;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly List<SheetContact> _uniformAnchors = [];
    private readonly List<(SheetContact Upper, SheetContact Lower)> _uniformLayers = [];

    private static bool IsUniformAnchor(string id) => id is
        "CMU3DSoroStorageRack" or
        "CMU3DMapStorageCrateDelivery" or
        "CMU3DBlackDesk" or
        "CMU3DHandRMCZippoExecCloud" or
        "CMU3DHybrisaRibbedWall" or
        "CMU3DLooseRMCSwatCMBUniform" or
        "CMU3DMapOuterwearCMCoatDressBluesEnlisted" or
        "CMU3DMapRMCArmorSecurity" or
        "CMU3DMapShowcaseRobot" or
        "CMU3DSteelTable" or
        "CMU3DStorageRack";

    // The shifts are measured in 128ths of a tile relative to nearby furniture
    // and other dropped objects. See folded_uniform_clearance.py.
    private void FitDroppedUniforms(Dictionary<EntityUid, Vector3> offsets)
    {
        for (var index = 0; index < _uniformPiles.Count; index++)
        {
            var item = _uniformPiles[index];
            if (!item.Primary || MathF.Abs(item.Shape.Yaw) > .0001f)
                continue;
            (string? Model, float X, float Y, int Dx, int Dy, int Above) rule = item.ModelId switch
            {
                "CMU3DMapFoldedUniformCMJumpsuitTShirtGray" =>
                    ("CMU3DSoroStorageRack", -0.25697f, -0.02822f, 0, 4, 0),
                "CMU3DMapFoldedUniformRMCJumpsuitPizza" =>
                    ("CMU3DMapStorageCrateDelivery", 0.456512f, -0.369963f, 0, 0, 1),
                "CMU3DMapFoldedUniformCMJumpsuitLiaisonBlue" =>
                    ("CMU3DHandRMCZippoExecCloud", -0.184036f, -0.27892f, 0, -4, 0),
                "CMU3DMapFoldedUniformCMJumpsuitLiaisonIvy" =>
                    ("CMU3DStorageRack", -0.040764f, -0.035736f, -41, 7, 0),
                "CMU3DMapFoldedUniformCMJumpsuitTShirtRed" =>
                    ("CMU3DMapShowcaseRobot", 0.0f, 0.0f, 0, 0, -1),
                "CMU3DMapFoldedUniformCMJumpsuitTShirtWhite" =>
                    ("CMU3DSteelTable", -0.00741f, -0.10548f, 0, -4, 0),
                "CMU3DMapFoldedUniformCMScrubsBlue" =>
                    ("CMU3DSteelTable", -0.27128f, 0.202585f, -2, 0, 0),
                "CMU3DMapFoldedUniformClothingUniformJumpskirtJanimaidmini" =>
                    ("CMU3DSteelTable", 0.0f, 0.0f, -21, -8, 0),
                "CMU3DMapFoldedUniformRMCJumpsuitBlueWorkwearChancesGoon" =>
                    ("CMU3DStorageRack", -0.222363f, -0.263596f, 10, 40, 0),
                "CMU3DMapFoldedUniformRMCJumpsuitCivilianFrontier" =>
                    ("CMU3DHybrisaRibbedWall", -0.258957f, -0.406105f, 10, -103, 0),
                "CMU3DMapFoldedUniformRMCJumpsuitCorrespondent" =>
                    ("CMU3DBlackDesk", 0.22418f, 0.26096f, 6, -77, 0),
                "CMU3DMapFoldedUniformRMCJumpsuitCorrespondentBlack" =>
                    ("CMU3DBlackDesk", 0.04709f, 0.313044f, 29, -84, 0),
                "CMU3DMapFoldedUniformRMCJumpsuitCorrespondentOrange" =>
                    ("CMU3DBlackDesk", 0.10959f, 0.313044f, 21, -84, 0),
                "CMU3DMapFoldedUniformRMCJumpsuitCorrespondentRed" =>
                    ("CMU3DBlackDesk", 0.27626f, 0.29221f, 0, -81, 0),
                "CMU3DMapFoldedUniformRMCJumpsuitLiaisonExpensiveSuit" =>
                    ("CMU3DHybrisaRibbedWall", 0.178543f, -0.406105f, 45, -80, 0),
                "CMU3DMapFoldedUniformRMCJumpsuitLiaisonPilot" =>
                    ("CMU3DHybrisaRibbedWall", 0.629636f, 0.10916f, 27, 61, 0),
                "CMU3DMapFoldedUniformRMCJumpsuitMercenaryMiner" =>
                    ("CMU3DMapShowcaseRobot", 0.0f, 0.0f, 0, 0, -1),
                "CMU3DMapFoldedUniformRMCJumpsuitOrange" =>
                    ("CMU3DSteelTable", 0.0f, 0.0f, -20, 28, 0),
                "CMU3DMapFoldedUniformRMCMarineUniformDressEnlisted" =>
                    ("CMU3DMapOuterwearCMCoatDressBluesEnlisted", 0.171875f, -0.140625f, 3, 19, 1),
                "CMU3DMapFoldedUniformRMCMarshalCMBUniform" =>
                    ("CMU3DMapRMCArmorSecurity", 0.0f, 0.0f, -41, 9, 0),
                "CMU3DMapFoldedUniformRMCSwatLeaderCMBUniform" =>
                    ("CMU3DLooseRMCSwatCMBUniform", -0.20313f, 0.046875f, 23, 17, 1),
                _ => default,
            };
            if (rule.Model == null)
                continue;
            foreach (var host in _uniformAnchors)
            {
                if (host.Parent != item.Parent || host.ModelId != rule.Model)
                    continue;
                if (host.ModelId is ("CMU3DSoroStorageRack" or "CMU3DMapStorageCrateDelivery") && MathF.Abs(host.Shape.Yaw) > .0001f)
                    continue;
                if (host.ModelId == "CMU3DMapStorageCrateDelivery" && !host.Shape.Parts.Any(part => part.Label == "Lid top"))
                    continue;
                var delta = item.Shape.Position - host.Shape.Position;
                if (MathF.Abs(delta.X - rule.X) > .0001f || MathF.Abs(delta.Y - rule.Y) > .0001f)
                    continue;
                var shift = new Vector2(rule.Dx, rule.Dy) / 128;
                offsets.TryGetValue(item.Shape.Uid, out var origin);
                offsets[item.Shape.Uid] = origin + new Vector3(shift, 0);
                _uniformPiles[index] = item with { Shape = item.Shape with { Position = item.Shape.Position + shift } };
                if (rule.Above > 0)
                    _uniformLayers.Add((item, host));
                else if (rule.Above < 0)
                    _uniformLayers.Add((host, item));
                break;
            }
        }
    }

    private void SettleDroppedUniforms(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var (upper, lower) in _uniformLayers)
        {
            offsets.TryGetValue(upper.Shape.Uid, out var current);
            offsets.TryGetValue(lower.Shape.Uid, out var basis);
            foreach (var part in lower.Shape.Parts)
            {
                part.Bounds(out _, out var high);
                current.Z = Math.Max(current.Z, basis.Z + high.Z + .002f);
            }
            offsets[upper.Shape.Uid] = current;
        }
    }
}
