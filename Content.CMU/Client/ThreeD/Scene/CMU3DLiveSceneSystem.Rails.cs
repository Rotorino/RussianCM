using System.Numerics;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly Dictionary<EntityUid, int> _railRanks = [];
    private readonly List<((int, uint, float, EntityUid) Order, Box2 Bounds)> _railFootprints = [];

    private void RankRails()
    {
        _railRanks.Clear();
        _railFootprints.Clear();
        foreach (var candidate in _ordered)
        {
            var source = candidate.Meta.EntityPrototype?.ID;
            if (source is not ("Rails" or "RailsJunctionRightTop" or "RailsJunctionLeftTop" or "RailsTurnNW" or "RailsTurnNE"))
                continue;
            var direction = SourceCardinal(candidate.Yaw);
            var yaw = ResidualSpriteYaw(candidate.Yaw, direction);
            var offset = direction switch
            {
                RsiDirection.East => -Vector2.UnitX,
                RsiDirection.West => Vector2.UnitX,
                RsiDirection.North => Vector2.UnitY,
                _ => -Vector2.UnitY,
            };
            // The 64px square frame contains a 64x31px track on one side.
            var center = candidate.Position + CMU3DSpriteAppearance.RotateOffset(offset * (33f/64), yaw);
            var half = offset.X == 0 ? new Vector2(1,31f/64) : new Vector2(31f/64,1);
            if (source != "Rails")
            {
                // Junctions lack the northernmost row. Turns lack one side column.
                offset = source switch
                {
                    "RailsTurnNW" => -Vector2.UnitX,
                    "RailsTurnNE" => Vector2.UnitX,
                    _ => -Vector2.UnitY,
                };
                yaw = candidate.Yaw;
                center = candidate.Position + CMU3DSpriteAppearance.RotateOffset(offset / 64, yaw);
                half = Vector2.One - Vector2.Abs(offset) / 64;
            }
            var c = MathF.Abs(MathF.Cos(yaw));
            var s = MathF.Abs(MathF.Sin(yaw));
            var extent = new Vector2(c*half.X+s*half.Y, s*half.X+c*half.Y);
            var sprite = candidate.Sprite;
            _railFootprints.Add(((sprite.DrawDepth, sprite.RenderOrder, -candidate.Position.Y+c+s, candidate.Uid),
                new Box2(center-extent, center+extent)));
        }
        _railFootprints.Sort((a,b) => a.Order.CompareTo(b.Order));
        for (var i = 0; i < _railFootprints.Count; i++)
        {
            var (order, bounds) = _railFootprints[i];
            var rank = 0;
            for (var j = 0; j < i; j++)
            {
                var (other, previous) = _railFootprints[j];
                if (MathF.Min(previous.Right,bounds.Right) - MathF.Max(previous.Left,bounds.Left) > .00001f &&
                    MathF.Min(previous.Top,bounds.Top) - MathF.Max(previous.Bottom,bounds.Bottom) > .00001f)
                    rank = Math.Max(rank, _railRanks[other.Item4] + 1);
            }
            _railRanks[order.Item4] = rank;
        }
    }
}
