using System.Numerics;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Distance detail for solid tile walls; openings and non-solid assemblies retain their authored parts.</summary>
public static class CMU3DSceneDetail
{
    public static IReadOnlyList<CMU3DModelPart> DistantWall(IReadOnlyList<CMU3DModelPart> parts)
    {
        CMU3DModelPart? core = null;
        var footprintMin = new Vector2(float.PositiveInfinity);
        var footprintMax = new Vector2(float.NegativeInfinity);
        var top = float.NegativeInfinity;
        foreach (var part in parts)
        {
            if (!part.Valid) return parts;
            part.Bounds(out var min, out var max);
            // Do not simplify oversized, tilted or recessed assemblies into a tile wall.
            if (min.X < -.6f || min.Y < -.6f || max.X > .6f || max.Y > .6f || min.Z < -.1f || max.Z > 3.25f)
                return parts;
            footprintMin = Vector2.Min(footprintMin, new Vector2(min.X, min.Y));
            footprintMax = Vector2.Max(footprintMax, new Vector2(max.X, max.Y));
            top = Math.Max(top, max.Z);
            if (part.Shape == CMU3DPartShape.Box && part.Yaw == 0 && part.Pitch == 0 &&
                part.Surface == null && part.Color.A == 1 && min.Z <= .05f && max.Z >= 1.5f &&
                min.X <= -.49f && min.Y <= -.49f && max.X >= .49f && max.Y >= .49f)
                core = part;
        }
        if (core == null || parts.Count < 2) return parts;
        // Keep the solid footprint and full height. Small face relief and an uneven
        // crown become one distant shell; nearby geometry remains the original model.
        // Geological cores stop short of the tile boundary to leave room for four
        // textured side faces. Their distant replacement must include those faces.
        var rock = core.Label == "solid geological backing" &&
                   footprintMin == new Vector2(-.5f) && footprintMax == new Vector2(.5f);
        // CMU14 - solid outcrops reuse one opaque strip on all four vertical sides.
        // Keep a single distant box and the original cap color.
        var wrap = rock && parts.Count == 9 && parts[4] == core &&
                   parts[5].Surface != null && MathF.Abs(top - core.Max.Z - .018f) < .00001f;
        for (var i = 5; wrap && i < parts.Count; ++i)
        {
            var face = parts[i];
            wrap = face.Surface?.Id == parts[5].Surface?.Id && !face.SurfaceFlipU &&
                   face.Shape == CMU3DPartShape.Box && face.Yaw == 0 && face.Pitch == 0 &&
                   face.SurfaceAxis == (i < 7 ? CMU3DSurfaceAxis.XZ : CMU3DSurfaceAxis.YZ);
        }
        return [new CMU3DModelPart
        {
            Label = wrap ? "distant geological shell" : string.Empty,
            Surface = wrap ? parts[5].Surface : null,
            Min = rock ? new Vector3(footprintMin, core.Min.Z) : core.Min,
            Max = rock ? new Vector3(footprintMax, top) : new Vector3(core.Max.X, core.Max.Y, top),
            Color = core.Color,
        }];
    }
}
