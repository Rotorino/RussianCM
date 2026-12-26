using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Shared.Maths;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Clips plain or source-matched grate cladding after the caller proves the exact source, anchoring and shared tile.</summary>
public static class CMU3DSlabCladding
{
    public static bool TryClip(CMU3DSceneBox box, Vector2 tileCenterRelativeOrigin, float gridYaw,
        IReadOnlyList<Box2> tileCenteredOpenings, out List<CMU3DSceneBox> fragments) =>
        Clip(box, tileCenterRelativeOrigin, gridYaw, tileCenteredOpenings, false, out fragments);

    private static bool Clip(CMU3DSceneBox box, Vector2 tileCenterRelativeOrigin, float gridYaw,
        IReadOnlyList<Box2> tileCenteredOpenings, bool pixelRun, out List<CMU3DSceneBox> fragments)
    {
        // Collection expressions emit CollectionsMarshal.SetCount, which the content sandbox forbids.
        fragments = new List<CMU3DSceneBox> { box };
        if (box.Shape != CMU3DPartShape.Box || box.Pitch != 0 ||
            !Finite(box.Center) || !Finite(box.HalfSize) || box.HalfSize.X <= 0 || box.HalfSize.Y <= 0 || box.HalfSize.Z <= 0 ||
            !float.IsFinite(tileCenterRelativeOrigin.X) || !float.IsFinite(tileCenterRelativeOrigin.Y) ||
            !float.IsFinite(box.Yaw) || !float.IsFinite(gridYaw) ||
            box.Center.Z - box.HalfSize.Z < -.1f || box.Center.Z + box.HalfSize.Z > .04f)
            return false;

        var relative = Math.IEEERemainder((double) box.Yaw - gridYaw, Math.Tau);
        var turn = (int) Math.Round(relative / (Math.PI / 2));
        if (Math.Abs(relative - turn * (Math.PI / 2)) > CMU3DSlabOpening.CardinalTolerance)
            return false;
        var c = MathF.Cos(gridYaw);
        var s = MathF.Sin(gridYaw);
        var delta = new Vector2(box.Center.X, box.Center.Y) - tileCenterRelativeOrigin;
        var center = new Vector2(c * delta.X + s * delta.Y, -s * delta.X + c * delta.Y);
        // Rotation round-off at exact source pixel boundaries must not emit sliver boxes.
        if (box.SurfaceIndex != 0 || pixelRun)
            center = new Vector2(SnapEdge(center.X), SnapEdge(center.Y));
        var half = (turn & 1) == 0
            ? new Vector2(box.HalfSize.X, box.HalfSize.Y)
            : new Vector2(box.HalfSize.Y, box.HalfSize.X);
        var slab = new Box2(center - half, center + half);
        if (!CMU3DSlabOpening.TrySubtract(slab, tileCenteredOpenings, out var rectangles))
            return false;
        if (box.SurfaceIndex != 0)
        {
            var index = box.SurfaceIndex - 27388;
            if ((uint) index >= CMU3DDeckGrateRuns.Surfaces.Length ||
                box.SurfaceAxis != CMU3DSurfaceAxis.XY || box.SurfaceFlipU)
                return false;
            var (width, height, pixels) = CMU3DDeckGrateRuns.Surfaces[index];
            if (MathF.Abs(box.HalfSize.X * 64 - width) > .001f || MathF.Abs(box.HalfSize.Y * 64 - height) > .001f)
                return false;
            if (rectangles.Count == 1 && rectangles[0] == slab)
                return true;

            // A resized textured box would stretch its UVs. Use solid pixel runs only across the cut.
            var cut = new List<CMU3DSceneBox>();
            if (rectangles.Count != 0)
            {
                var cos = MathF.Cos(box.Yaw);
                var sin = MathF.Sin(box.Yaw);
                foreach (var run in pixels)
                {
                    var x = (run.Left + run.Right - width) / 64f;
                    var y = (height - run.Top - run.Bottom) / 64f;
                    var strip = box with
                    {
                        Center = box.Center + new Vector3(cos * x - sin * y, sin * x + cos * y, 0),
                        HalfSize = new Vector3((run.Right - run.Left) / 64f, (run.Bottom - run.Top) / 64f, box.HalfSize.Z),
                        SurfaceIndex = 0,
                        Color = new Color(run.R, run.G, run.B),
                    };
                    if (!Clip(strip, tileCenterRelativeOrigin, gridYaw, tileCenteredOpenings, true, out var pieces) ||
                        cut.Count + pieces.Count > CMU3DSlabOpening.MaxFragments)
                        return false;
                    cut.AddRange(pieces);
                }
            }
            fragments = cut;
            return true;
        }
        if (rectangles.Count == 1 && rectangles[0] == slab)
            return true;

        var result = new List<CMU3DSceneBox>(rectangles.Count);
        foreach (var rectangle in rectangles)
        {
            var middle = (rectangle.BottomLeft + rectangle.TopRight) / 2;
            var world = tileCenterRelativeOrigin + new Vector2(c * middle.X - s * middle.Y, s * middle.X + c * middle.Y);
            if (!float.IsFinite(world.X) || !float.IsFinite(world.Y))
                return false;
            result.Add(box with
            {
                Center = new Vector3(world, box.Center.Z),
                HalfSize = new Vector3(rectangle.Width / 2, rectangle.Height / 2, box.HalfSize.Z),
                Yaw = gridYaw,
            });
        }
        fragments = result;
        return true;
    }

    private static float SnapEdge(float value)
    {
        var aligned = MathF.Round(value * 64f) / 64f;
        return MathF.Abs(aligned - value) < .000001f ? aligned : value;
    }

    private static bool Finite(Vector3 value) => float.IsFinite(value.X) && float.IsFinite(value.Y) && float.IsFinite(value.Z);
}
