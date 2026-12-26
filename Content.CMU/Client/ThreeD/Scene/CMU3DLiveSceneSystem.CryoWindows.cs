using System.Numerics;
using Robust.Shared.Map;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly record struct FixtureAnchor(EntityCoordinates Coordinates, Vector2 Position, float Elevation, bool Workstation = false);
    private readonly Dictionary<FixtureAnchor, float> _cryoTankYaws = [];
    private readonly Dictionary<EntityUid, (FixtureAnchor Anchor, float Yaw)> _cryoWindows = [];

    internal void CollectCryoWindow(EntityUid uid, string model, Vector2 position, float yaw, EntityUid map)
    {
        var edge = model == "CMU3DEdgeUraniumReinforcedWindowDirectional";
        var desk = model.StartsWith("CMU3DMapWorkstation", StringComparison.Ordinal) &&
                   (model.EndsWith("North", StringComparison.Ordinal) || model.EndsWith("South", StringComparison.Ordinal));
        var window = edge || model == "CMU3DDirectionalReinforcedWindow";
        if (!window && !desk && model is not ("CMU3DMapRMCAlienTank" or "CMU3DMapRMCAlienTankEmpty" or
            "CMU3DMapRMCAlienTankBroken" or "CMU3DMapRMCAlienTankLarva" or "CMU3DMapRMCAlienTankParasite"))
            return;
        var anchor = new FixtureAnchor(Transform(uid).Coordinates, position, _elevation.PhysicalHeight(uid, _elevation.Depth(map), true), edge || desk);
        if (window)
            _cryoWindows[uid] = (anchor, yaw);
        else
            _cryoTankYaws[anchor] = yaw;
    }

    private void FitCryoWindows()
    {
        if (_cryoTankYaws.Count == 0 || _cryoWindows.Count == 0)
            return;
        for (var i = 0; i < _boxes.Count; i++)
            _boxes[i] = FitCryoWindow(_boxes[i]);
    }

    internal CMU3DSceneBox FitCryoWindow(CMU3DSceneBox box)
    {
        if (box.Source is not {} uid || !_cryoWindows.TryGetValue(uid, out var window) ||
            !_cryoTankYaws.TryGetValue(window.Anchor, out var tankYaw))
            return box;
        var angle = window.Yaw - tankYaw;
        if (MathF.Abs(MathF.Cos(angle)) > 1e-5f)
            return box;
        // Preserve the exterior of each rail and pane. The tank extends one source
        // pixel farther to its right, so opposite-facing windows have different webs.
        var limit = -(MathF.Sin(angle) > 0 ? 14 : 13) / 32f - .002f;
        var inward = new Vector2(-MathF.Sin(window.Yaw), MathF.Cos(window.Yaw));
        var center = Vector2.Dot(new Vector2(box.Center.X, box.Center.Y) - window.Anchor.Position, inward);
        if (window.Anchor.Workstation)
        {
            // Preserve the exterior edge and the glass centerline within the narrower web.
            const float ratio = (.5f - 14f / 32f - .002f) / (7f / 32f);
            return box with
            {
                Center = box.Center - new Vector3(inward * ((center + .5f) * (1 - ratio)), 0),
                HalfSize = new Vector3(box.HalfSize.X, box.HalfSize.Y * ratio, box.HalfSize.Z),
            };
        }
        var cut = center + box.HalfSize.Y - limit;
        if (cut <= 0 || cut >= 2 * box.HalfSize.Y)
            return box;
        return box with
        {
            Center = box.Center - new Vector3(inward * (cut / 2), 0),
            HalfSize = box.HalfSize - new Vector3(0, cut / 2, 0),
        };
    }
}
