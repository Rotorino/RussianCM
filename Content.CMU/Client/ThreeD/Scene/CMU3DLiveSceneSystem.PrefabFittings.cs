using System.Numerics;
using System.Linq;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal readonly record struct RoofRect(Vector2 Center, Vector2 Axis, Vector2 Half, float Top)
    {
        private float Radius(Vector2 normal) => Half.X*MathF.Abs(Vector2.Dot(Axis,normal)) +
            Half.Y*MathF.Abs(Axis.X*normal.Y-Axis.Y*normal.X);

        public bool Intersects(RoofRect other)
        {
            var d = other.Center-Center;
            return IntersectsAxis(other,d,Axis) && IntersectsAxis(other,d,new Vector2(-Axis.Y,Axis.X)) &&
                IntersectsAxis(other,d,other.Axis) && IntersectsAxis(other,d,new Vector2(-other.Axis.Y,other.Axis.X));
        }

        private bool IntersectsAxis(RoofRect other, Vector2 delta, Vector2 normal) =>
            MathF.Abs(Vector2.Dot(delta,normal)) < Radius(normal)+other.Radius(normal)-.00001f;
    }

    private static readonly string[] RoofOwners = ["RMCWallPrefabOrange","RMCPrefabWhite","RMCPrefabOrange",
        "RMCPrefabPink","RMCPrefabRed","RMCContainer","RCMWallShiva","RMCWallStrata","CMWallSolarisHull",
        "RMCStructureLattice","RMCCommunicationsTowerProp","RMCPlatform","CMPlatform"];
    private readonly List<(EntityUid Uid, EntityUid Parent, RoofRect Rect)> _roofSupports = [];
    private readonly List<(EntityUid Uid, EntityUid Parent, RoofRect Rect, float Elevation)> _roofFeet = [];

    private void CollectRoofFootprints(EntityUid uid, string id, CMU3DModelPrototype model, Vector2 position,
        float yaw, IReadOnlyList<CMU3DModelPart> parts, EntityUid map)
    {
        var fitting = model.ID.StartsWith("CMU3DFittingRMCPrefab",StringComparison.Ordinal);
        if (!fitting && !RoofOwners.Any(prefix => id.StartsWith(prefix,StringComparison.Ordinal)))
            return;
        var parent = Transform(uid).ParentUid;
        var elevation = _elevation.PhysicalHeight(uid,_elevation.Depth(map),true);
        var c = MathF.Cos(yaw);
        var s = MathF.Sin(yaw);
        foreach (var part in parts)
        {
            if (part.Shape != CMU3DPartShape.Box || part.Pitch != 0 ||
                fitting && part.Label is not ("Mounting foot" or "Module housing"))
                continue;
            var mid = (part.Min+part.Max)*.5f;
            var half = (part.Max-part.Min)*.5f;
            var axis = yaw+part.YawRadians;
            var rect = new RoofRect(position+new Vector2(mid.X*c-mid.Y*s,mid.X*s+mid.Y*c),
                new Vector2(MathF.Cos(axis),MathF.Sin(axis)),new Vector2(half.X,half.Y),part.Max.Z+elevation);
            if (fitting)
                _roofFeet.Add((uid,parent,rect,elevation));
            else
                _roofSupports.Add((uid,parent,rect));
        }
    }

    private void PlaceRoofFittings()
    {
        foreach (var foot in _roofFeet)
        {
            var offset = _surfaceOffsets.GetValueOrDefault(foot.Uid);
            var height = offset.Z;
            foreach (var support in _roofSupports)
            {
                if (foot.Parent != support.Parent)
                    continue;
                var seat = _surfaceOffsets.GetValueOrDefault(support.Uid);
                var top = support.Rect.Top+seat.Z-foot.Elevation;
                if (top > height && foot.Rect.Intersects(support.Rect with
                    { Center = support.Rect.Center+new Vector2(seat.X,seat.Y) }))
                    height = top;
            }
            if (height > offset.Z)
                _surfaceOffsets[foot.Uid] = new Vector3(offset.X,offset.Y,height);
        }
    }
}
