using System.Numerics;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly Dictionary<FixtureAnchor, float> _frameHullYaws = [];
    private readonly Dictionary<EntityUid, (FixtureAnchor Anchor, float Yaw)> _shuttleFrames = [];

    internal void CollectShuttleFrame(EntityUid uid, string model, Vector2 position, float yaw, EntityUid map)
    {
        if (model is not ("CMU3DMapRMCComputerFrameUnfinished" or "CMU3DShipHullRMCERTShuttleWallStandard20"))
            return;
        var anchor = new FixtureAnchor(Transform(uid).Coordinates, position, _elevation.PhysicalHeight(uid, _elevation.Depth(map), true));
        if (model == "CMU3DMapRMCComputerFrameUnfinished")
            _shuttleFrames[uid] = (anchor, yaw);
        else
            _frameHullYaws[anchor] = yaw;
    }

    private void FitShuttleFrames()
    {
        if (_frameHullYaws.Count == 0 || _shuttleFrames.Count == 0)
            return;
        for (var i = 0; i < _boxes.Count; i++)
            _boxes[i] = FitShuttleFrame(_boxes[i]);
    }

    internal CMU3DSceneBox FitShuttleFrame(CMU3DSceneBox box)
    {
        if (box.Source is not {} uid || !_shuttleFrames.TryGetValue(uid, out var frame) ||
            !_frameHullYaws.TryGetValue(frame.Anchor, out var hullYaw) ||
            MathF.Abs(MathF.IEEERemainder(frame.Yaw - hullYaw, MathF.Tau)) > .00001f)
            return box;
        var rear = new Vector2(-MathF.Sin(frame.Yaw), MathF.Cos(frame.Yaw));
        var depth = Vector2.Dot(new Vector2(box.Center.X, box.Center.Y) - frame.Anchor.Position, rear);
        var fitted = -.502f + (depth - .25f) * .375f;
        return box with
        {
            Center = box.Center + new Vector3(rear * (fitted - depth), 0),
            HalfSize = new Vector3(box.HalfSize.X, box.HalfSize.Y * .375f, box.HalfSize.Z),
        };
    }
}
