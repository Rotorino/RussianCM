using System;
using System.Numerics;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private float HangarFloorOffset(EntityUid uid, Vector2 origin, float yaw)
    {
        if (MathF.Abs(MathF.Sin(2 * yaw)) > .0001f)
            return 0;
        var transform = Transform(uid);
        var best = 0f;
        foreach (var peer in _ordered)
        {
            var id = peer.Meta.EntityPrototype?.ID;
            if (id is not ("CMCatwalk" or "CMCatwalkPrison") ||
                _catalog?.Resolve(id) is not { Exact: true } grate ||
                grate.Model.ID != (id == "CMCatwalk" ? "CMU3DMetalCatwalk" : "CMU3DPrisonCatwalk") ||
                TerminatingOrDeleted(peer.Uid) ||
                !peer.Sprite.Visible || peer.Sprite.Offset != Vector2.Zero || peer.Sprite.Scale != Vector2.One ||
                peer.Sprite.Rotation != Angle.Zero || Transform(peer.Uid).ParentUid != transform.ParentUid)
                continue;
            var center = peer.Position - origin;
            var angle = CMU3DSceneLayout.RenderYaw(grate.Model, peer.Yaw, peer.Sprite.NoRotation, peer.Sprite.SnapCardinals);
            if (MathF.Abs(MathF.Sin(2 * angle)) > .0001f)
                continue;
            var c = MathF.Round(MathF.Cos(angle));
            var s = MathF.Round(MathF.Sin(angle));
            foreach (var foot in _entityBoxes)
            {
                var half = foot.AxisAlignedHalfSize;
                if (foot.Center.Z - half.Z > .00001f || MathF.Abs(foot.Center.X - center.X) >= .5f + half.X ||
                    MathF.Abs(foot.Center.Y - center.Y) >= .5f + half.Y)
                    continue;
                foreach (var bar in grate.Model.Parts)
                {
                    if (bar.Max.Z <= best || bar.Max.Z > .05f)
                        continue;
                    var x1 = center.X + c * bar.Min.X - s * bar.Min.Y;
                    var y1 = center.Y + s * bar.Min.X + c * bar.Min.Y;
                    var x2 = center.X + c * bar.Max.X - s * bar.Max.Y;
                    var y2 = center.Y + s * bar.Max.X + c * bar.Max.Y;
                    if (MathF.Min(foot.Center.X + half.X, MathF.Max(x1, x2)) -
                        MathF.Max(foot.Center.X - half.X, MathF.Min(x1, x2)) > .00001f &&
                        MathF.Min(foot.Center.Y + half.Y, MathF.Max(y1, y2)) -
                        MathF.Max(foot.Center.Y - half.Y, MathF.Min(y1, y2)) > .00001f)
                        best = bar.Max.Z;
                }
            }
        }
        return best > 0 ? best + .002f : 0;
    }
}
