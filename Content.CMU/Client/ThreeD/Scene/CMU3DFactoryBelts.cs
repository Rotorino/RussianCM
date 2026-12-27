using System.Numerics;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Keep the painted strips below the deck in sprite order, including opposing turns.</summary>
internal sealed class CMU3DFactoryBelts
{
    private readonly record struct Belt(EntityUid Parent, EntityUid Uid, int Depth, uint Order, float Y,
        Vector2 Center, Vector2 Half, int Start, int Count);

    private readonly List<Belt> _belts = new();

    public void Add(EntityUid parent, EntityUid uid, int depth, uint order, Vector2 position, float yaw,
        int start, int count)
    {
        if (count == 0)
            return;
        // Rows 35 through 63 of a 64px frame. The stock sorting bound is the full square.
        var (s, c) = MathF.SinCos(yaw);
        var center = position + new Vector2(s, -c) * (35f / 64);
        var half = new Vector2(MathF.Abs(c), MathF.Abs(s)) +
            new Vector2(MathF.Abs(s), MathF.Abs(c)) * (29f / 64);
        _belts.Add(new Belt(parent, uid, depth, order, -position.Y, center, half, start, count));
    }

    public void Fit(List<CMU3DSceneBox> boxes)
    {
        if (_belts.Count < 2)
            return;
        _belts.Sort((a, b) => (a.Depth, a.Order, a.Y, a.Uid).CompareTo((b.Depth, b.Order, b.Y, b.Uid)));
        var ranks = new int[_belts.Count];
        for (var i = 0; i < _belts.Count; i++)
        {
            var belt = _belts[i];
            for (var j = 0; j < i; j++)
            {
                var other = _belts[j];
                var distance = Vector2.Abs(belt.Center - other.Center) - belt.Half - other.Half;
                if (belt.Parent == other.Parent && distance.X < -.00001f && distance.Y < -.00001f)
                    ranks[i] = Math.Max(ranks[i], ranks[j] + 1);
            }
            if (ranks[i] == 0)
                continue;
            var halfRise = ranks[i] * .000675f;
            for (var k = belt.Start; k < belt.Start + belt.Count && k < boxes.Count; k++)
            {
                var box = boxes[k];
                if (box.Source != belt.Uid)
                    continue;
                boxes[k] = box with
                {
                    Center = box.Center + Vector3.UnitZ * halfRise,
                    HalfSize = box.HalfSize + Vector3.UnitZ * halfRise,
                };
            }
        }
    }
}
