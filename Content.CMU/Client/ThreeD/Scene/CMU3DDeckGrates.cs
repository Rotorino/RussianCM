using System.Numerics;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Retain the existing support height while ordering co-located grate surfaces.</summary>
internal sealed class CMU3DDeckGrates
{
    private readonly record struct Grate(EntityUid Uid, int Depth, uint Order, int Start, int Count);
    private readonly Dictionary<(EntityUid, Vector2), List<Grate>> _groups = new();

    public static bool Includes(string id) => id is "CMU3DMetalCatwalk" or "CMU3DPrisonCatwalk" or
        "CMU3DHybrisaElevatorGrate" or "CMU3DHybrisaLatticeCatwalk" or "CMU3DStrataCatwalk" or
        "CMU3DColonyGratingRMCGrate";

    public void Add(EntityUid parent, Vector2 position, EntityUid uid, int depth, uint order, int start, int count)
    {
        if (count == 0)
            return;
        var key = (parent, position);
        if (!_groups.TryGetValue(key, out var group))
            _groups[key] = group = new List<Grate>();
        group.Add(new Grate(uid, depth, order, start, count));
    }

    public void Fit(List<CMU3DSceneBox> boxes)
    {
        foreach (var group in _groups.Values)
        {
            if (group.Count < 2)
                continue;

            // All supported FloorTiles have a common 32px sorting bound.
            group.Sort((a,b) => (a.Depth,a.Order,a.Uid).CompareTo((b.Depth,b.Order,b.Uid)));
            var limits = new (float Low, float High)[group.Count];
            var high = float.NegativeInfinity;
            var valid = true;
            for (var j = 0; j < group.Count; j++)
            {
                var g = group[j];
                var low = float.PositiveInfinity;
                var top = float.NegativeInfinity;
                for (var i = g.Start; i < g.Start + g.Count; i++)
                {
                    if (i >= boxes.Count || boxes[i].Source != g.Uid)
                    {
                        valid = false;
                        break;
                    }
                    low = MathF.Min(low, boxes[i].Center.Z - boxes[i].HalfSize.Z);
                    top = MathF.Max(top, boxes[i].Center.Z + boxes[i].HalfSize.Z);
                }
                valid &= top > low;
                high = MathF.Max(high,top);
                limits[j] = (low,top);
            }
            if (!valid || high <= .007f)
                continue;

            var span = (high - .007f) / group.Count;
            for (var j = 0; j < group.Count; j++)
            {
                var g = group[j];
                var (low,top) = limits[j];
                var scale = span / (top - low);
                for (var i = g.Start; i < g.Start + g.Count; i++)
                {
                    var box = boxes[i];
                    boxes[i] = box with
                    {
                        Center = box.Center with { Z = .007f + span * j + (box.Center.Z - low) * scale },
                        HalfSize = box.HalfSize with { Z = box.HalfSize.Z * scale },
                    };
                }
            }
        }
    }
}
