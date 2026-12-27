using System.Numerics;
using Content.Shared.CMU14.Round.GunGame;
using Robust.Client.Graphics;
using Robust.Shared.Enums;

namespace Content.Client.CMU14.Round.GunGame;

/// <summary>All three views project the same tile distances and server deadline.</summary>
internal sealed class CMUGunGameRings
{
    private const int Segments = 128;
    private static readonly Color Origin = Color.FromHex("#EC9A70");
    private static readonly Color Moving = Color.FromHex("#FFF1A3");
    private static readonly Color Destination = Color.FromHex("#51FFCD");
    private static readonly Vector2[] UnitCircle = BuildCircle();
    private readonly Vector2[] _outline = new Vector2[Segments * 6];
    private readonly Vector2[] _fill = new Vector2[Segments * 6];

    private static Vector2[] BuildCircle()
    {
        var points = new Vector2[Segments + 1];
        for (var i = 0; i < Segments; i++)
        {
            var angle = MathF.Tau * i / Segments;
            points[i] = new Vector2(MathF.Cos(angle), MathF.Sin(angle));
        }
        points[^1] = points[0];
        return points;
    }

    internal static float Progress(CMUGunGameComponent game, TimeSpan now)
    {
        if (game.RelocateAt is not { } end || game.MoveDuration <= TimeSpan.Zero)
            return 1;
        return Math.Clamp(1 - (float) ((end - now) / game.MoveDuration), 0, 1);
    }

    public void Draw(DrawingHandleScreen handle, CMUGunGameComponent game, TimeSpan now,
        Func<Vector2, Vector2> project, bool tactical)
    {
        var target = tactical ? game.GridCenter : game.Center.Position;
        if (game.RelocateAt != null)
        {
            var start = tactical ? game.PreviousGridCenter : game.PreviousCenter;
            Ring(start, Origin, true);
            Ring(Vector2.Lerp(start, target, Progress(game, now)), Moving, false);
        }
        Ring(target, Destination, false);

        void Ring(Vector2 center, Color color, bool dashed)
        {
            var previous = project(center + UnitCircle[0] * game.Radius);
            // Submit a single outline and fill per ring, even during a three-ring rotation.
            Span<Vector2> outline = _outline;
            Span<Vector2> fill = _fill;
            var count = 0;
            for (var i = 1; i <= Segments; i++)
            {
                var next = project(center + UnitCircle[i] * game.Radius);
                var delta = next - previous;
                // The 3D tactical camera returns this sentinel for points behind its near plane.
                if ((!dashed || (i - 1) % 4 < 2) && previous != new Vector2(-10000) &&
                    next != new Vector2(-10000) && delta.LengthSquared() > 0.0001f)
                {
                    var normal = Vector2.Normalize(new Vector2(-delta.Y, delta.X));
                    var half = tactical ? 1.25f : 2f;
                    Segment(outline[count..], previous, next, normal * (half + 1));
                    Segment(fill[count..], previous, next, normal * half);
                    count += 6;
                }
                previous = next;
            }
            if (count == 0)
                return;
            handle.DrawPrimitives(DrawPrimitiveTopology.TriangleList, outline[..count], Color.Black.WithAlpha(0.62f));
            handle.DrawPrimitives(DrawPrimitiveTopology.TriangleList, fill[..count], color);
        }

        static void Segment(Span<Vector2> vertices, Vector2 from, Vector2 to, Vector2 width)
        {
            vertices[0] = from - width;
            vertices[1] = vertices[4] = from + width;
            vertices[2] = vertices[3] = to - width;
            vertices[5] = to + width;
        }
    }
}
