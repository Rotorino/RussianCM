using System.Numerics;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly record struct ShopFootprint(EntityUid Uid, Vector2 Position, float Yaw, IReadOnlyList<CMU3DModelPart> Parts);
    private readonly List<ShopFootprint> _shopCounters = [];
    private readonly List<ShopFootprint> _shopSideWalls = [];

    private static (Vector3 Low, Vector3 High) ShopSideBounds(CMU3DModelPart part, float relative)
    {
        var c = MathF.Cos(relative);
        var s = MathF.Sin(relative);
        part.Bounds(out var min, out var max);
        return (new Vector3(Math.Min(min.X*c,max.X*c)+Math.Min(-min.Y*s,-max.Y*s),
                    Math.Min(min.X*s,max.X*s)+Math.Min(min.Y*c,max.Y*c),min.Z),
                new Vector3(Math.Max(min.X*c,max.X*c)+Math.Max(-min.Y*s,-max.Y*s),
                    Math.Max(min.X*s,max.X*s)+Math.Max(min.Y*c,max.Y*c),max.Z));
    }

    internal static float ShopSideClearance(IReadOnlyList<CMU3DModelPart> cabinet, IReadOnlyList<CMU3DModelPart> wall,
        Vector2 delta, float cabinetYaw, float wallYaw)
    {
        var c = MathF.Cos(cabinetYaw);
        var s = MathF.Sin(cabinetYaw);
        var along = delta.X*c + delta.Y*s;
        var relative = wallYaw - cabinetYaw;
        if (MathF.Abs(MathF.Abs(along)-1) > .0001f || MathF.Abs(delta.Y*c-delta.X*s) > .0001f ||
            MathF.Abs(MathF.Sin(2*relative)) > .0001f)
            return 0;
        var shift = 0f;
        foreach (var trim in wall)
        {
            var (near, far) = ShopSideBounds(trim,relative);
            foreach (var housing in cabinet)
            {
                housing.Bounds(out var low,out var high);
                if (Math.Min(far.Y,high.Y) <= Math.Max(near.Y,low.Y)+1e-6f ||
                    Math.Min(far.Z,high.Z) <= Math.Max(near.Z,low.Z)+1e-6f)
                    continue;
                shift = along > 0 ? Math.Min(shift,along+near.X-high.X) : Math.Max(shift,along+far.X-low.X);
            }
        }
        return MathF.Abs(shift) <= 1f/16 ? shift : 0;
    }

    private void PlaceShopCounters()
    {
        if (_shopCounters.Count == 0 || _shopSideWalls.Count == 0)
            return;
        var visited = new HashSet<EntityUid>();
        var bank = new List<ShopFootprint>();
        foreach (var first in _shopCounters)
        {
            if (!visited.Add(first.Uid))
                continue;
            bank.Clear();
            bank.Add(first);
            var left = 0f;
            var right = 0f;
            var axis = new Vector2(MathF.Cos(first.Yaw),MathF.Sin(first.Yaw));
            for (var i = 0; i < bank.Count; i++)
            {
                var cabinet = bank[i];
                var parent = Transform(cabinet.Uid).ParentUid;
                foreach (var other in _shopCounters)
                {
                    if (visited.Contains(other.Uid) || Transform(other.Uid).ParentUid != parent ||
                        MathF.Cos(other.Yaw-cabinet.Yaw) < .999999f)
                        continue;
                    var delta = other.Position-cabinet.Position;
                    if (Math.Min((delta-axis).LengthSquared(),(delta+axis).LengthSquared()) > 1e-8f)
                        continue;
                    visited.Add(other.Uid);
                    bank.Add(other);
                }
                foreach (var wall in _shopSideWalls)
                {
                    if (Transform(wall.Uid).ParentUid != parent)
                        continue;
                    var shift = ShopSideClearance(cabinet.Parts,wall.Parts,wall.Position-cabinet.Position,cabinet.Yaw,wall.Yaw);
                    left = Math.Min(left,shift);
                    right = Math.Max(right,shift);
                }
            }
            if ((left < 0) == (right > 0))
                continue;
            var offset = new Vector3(axis,0) * (left+right);
            foreach (var counter in bank)
                _surfaceOffsets[counter.Uid] = _surfaceOffsets.GetValueOrDefault(counter.Uid) + offset;
        }
    }
}
