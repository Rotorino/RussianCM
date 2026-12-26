using System.Numerics;
using System.Linq;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly List<ShopFootprint> _cashSnackVendors = [];

    internal static CMU3DModelPart[] RecessedCashVendor(IReadOnlyList<CMU3DModelPart> parts)
    {
        var rear = parts.Max(p => p.Max.Y);
        Vector3 Face(Vector3 point) => new(point.X,rear+(point.Y-rear)*.1f,point.Z);
        return parts.Select(p => new CMU3DModelPart
        {
            Label=p.Label, Min=Face(p.Min), Max=Face(p.Max), Color=p.Color, Unshaded=p.Unshaded,
            Surface=p.Surface, SurfaceAxis=p.SurfaceAxis, Shape=p.Shape,
        }).ToArray();
    }

    internal static Vector2 CashVendorFloorPropOffset(IReadOnlyList<CMU3DModelPart> prop, float yaw,
        IReadOnlyList<CMU3DModelPart> vendor, float vendorYaw, Vector2 delta)
    {
        var c = MathF.Cos(vendorYaw);
        var s = MathF.Sin(vendorYaw);
        var center = new Vector3(c*delta.X+s*delta.Y, c*delta.Y-s*delta.X, 0);
        if (center.Y > 0 || delta.LengthSquared() > .75f*.75f)
            return Vector2.Zero;
        var distance = 0f;
        foreach (var part in prop)
        {
            var (low, high) = ShopSideBounds(part, yaw-vendorYaw);
            low += center;
            high += center;
            foreach (var cabinet in vendor)
            {
                cabinet.Bounds(out var near, out var far);
                if (Math.Min(high.X,far.X) > Math.Max(low.X,near.X) &&
                    Math.Min(high.Y,far.Y) > Math.Max(low.Y,near.Y) &&
                    Math.Min(high.Z,far.Z) > Math.Max(low.Z,near.Z))
                    distance = Math.Max(distance, high.Y-near.Y+.002f);
            }
        }
        return new Vector2(s,-c)*distance;
    }

    private Vector2 CashVendorFloorClearance(EntityUid uid, CMU3DModelPrototype model, Vector2 position, float yaw)
    {
        if (Transform(uid).GridUid is not { } grid)
            return Vector2.Zero;
        var shift = Vector2.Zero;
        foreach (var vendor in _cashSnackVendors)
        {
            if (Transform(vendor.Uid).GridUid != grid)
                continue;
            var offset = CashVendorFloorPropOffset(model.Parts,yaw,vendor.Parts,vendor.Yaw,position-vendor.Position);
            if (offset == Vector2.Zero)
                continue;
            if (shift != Vector2.Zero)
                return Vector2.Zero;
            shift = offset;
        }
        return shift != Vector2.Zero && CMU3DScenePlacement.Offset(model,uid,position+shift,_surfaces,yaw)==0
            ? shift : Vector2.Zero;
    }
}
