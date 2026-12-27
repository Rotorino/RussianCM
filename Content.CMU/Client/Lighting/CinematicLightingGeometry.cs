using System.Numerics;

namespace Content.Client.CMU14.Lighting;

/// <summary>
/// Visibility polygons from the actual, transformed occluder edges. Every endpoint is sampled on
/// both sides, so thin diagonal obstacles clip the source instead of falling between regular rays.
/// No physics raycasts, shadow-light slots, readbacks, or gameplay visibility changes are involved.
/// </summary>
public static class CinematicLightingGeometry
{
    public readonly record struct Edge(Vector2 A, Vector2 B);

    /// <summary>Match native noRot and cardinal RSI rendering when placing authored sprite-local effects.</summary>
    public static Angle RenderedRotation(Angle world, Angle eye, bool noRotation, bool snapCardinals)
    {
        if (noRotation)
            return -eye;
        var cardinal = snapCardinals ? (world + eye).Reduced().FlipPositive().RoundToCardinalAngle() : Angle.Zero;
        return world - cardinal;
    }

    internal static float Coverage(Box2 bounds, Vector2 center, float radius)
    {
        if (!float.IsFinite(radius) || radius <= 0f)
            return 0f;
        var closest = Vector2.Clamp(center, bounds.BottomLeft, bounds.TopRight);
        var fraction = Vector2.DistanceSquared(center, closest) / (radius * radius);
        return fraction < 1f ? (1f - fraction) * (1f - fraction) : 0f;
    }

    internal static float BudgetGain(float score, float cutoff)
    {
        if (score <= cutoff)
            return 0f;
        var t = Math.Clamp((score - cutoff) / (0.3f * score), 0f, 1f);
        return t * t * (3f - 2f * t);
    }

    public static float Cross(Vector2 a, Vector2 b) => a.X * b.Y - a.Y * b.X;

    public static float RayDistance(Vector2 origin, Vector2 direction, in Edge edge, float maximum)
    {
        var segment = edge.B - edge.A;
        var determinant = Cross(direction, segment);
        if (MathF.Abs(determinant) < 0.000001f)
            return maximum;

        var offset = edge.A - origin;
        var distance = Cross(offset, segment) / determinant;
        var along = Cross(offset, direction) / determinant;
        return distance >= 0f && distance < maximum && along >= 0f && along <= 1f
            ? distance
            : maximum;
    }

    public static float DistanceSquared(Vector2 point, in Edge edge)
    {
        var delta = edge.B - edge.A;
        var length = delta.LengthSquared();
        var t = length > 0f ? Math.Clamp(Vector2.Dot(point - edge.A, delta) / length, 0f, 1f) : 0f;
        return Vector2.DistanceSquared(point, edge.A + delta * t);
    }

    public static bool PointInsidePolygon(Vector2 point, ReadOnlySpan<Vector2> polygon)
    {
        var inside = false;
        for (int i = 0, j = polygon.Length - 1; i < polygon.Length; j = i++)
        {
            var a = polygon[i];
            var b = polygon[j];
            if ((a.Y > point.Y) != (b.Y > point.Y)
                && point.X < (b.X - a.X) * (point.Y - a.Y) / (b.Y - a.Y) + a.X)
                inside = !inside;
        }
        return inside;
    }

    /// <summary>A luminous wall face may enter the solid union, never exit its far face. Edges are CCW.</summary>
    public static bool ReceiverRouteIsSafe(Vector2 origin, Vector2 luminous, Vector2 axis, float span,
        ReadOnlySpan<Edge> edges)
    {
        if (!float.IsFinite(span) || span <= 0f || span > 1f
            || Vector2.DistanceSquared(origin, luminous) > 0.75f * 0.75f)
            return false;
        var hits = new List<ReceiverHit>(32);
        for (var sample = -1; sample <= 1; sample++)
        {
            hits.Clear();
            var delta = luminous + axis * (span * sample) - origin;
            var length = delta.Length();
            if (!float.IsFinite(length))
                return false;
            if (length < 0.001f)
                continue;
            var direction = delta / length;
            foreach (var edge in edges)
            {
                var hit = RayDistance(origin, direction, edge, length);
                if (hit < length - 0.001f)
                    hits.Add(new ReceiverHit(hit, Cross(direction, edge.B - edge.A) < 0f ? 1 : -1));
            }
            hits.Sort(static (a, b) => a.Distance.CompareTo(b.Distance));
            var coverage = 0;
            for (var i = 0; i < hits.Count;)
            {
                var end = i + 1;
                var change = hits[i].Change;
                while (end < hits.Count && MathF.Abs(hits[end].Distance - hits[i].Distance) < 0.0001f)
                {
                    change += hits[end].Change;
                    end++;
                }
                var next = coverage + change;
                // Shared seams have zero net change. Overlapping solids raise coverage;
                // duplicate polygons must never cancel each other into an apparent opening.
                if (next < 0 || coverage > 0 && next == 0)
                    return false;
                coverage = next;
                i = end;
            }
        }
        return true;
    }

    private readonly record struct ReceiverHit(float Distance, int Change);

    /// <summary>On overflow, callers must omit the source rather than use an incomplete mask.</summary>
    public static bool Build(
        Vector2 origin,
        float radius,
        ReadOnlySpan<Edge> edges,
        int circleSegments,
        int edgeBudget,
        List<Edge> localEdges,
        List<float> angles,
        List<Vector2> vertices)
    {
        vertices.Clear();
        localEdges.Clear();
        angles.Clear();
        if (!float.IsFinite(radius) || radius <= 0f || circleSegments < 3)
            return false;

        foreach (ref readonly var edge in edges)
        {
            if (DistanceSquared(origin, edge) > radius * radius)
                continue;
            if (localEdges.Count >= edgeBudget)
                return false;
            localEdges.Add(edge);
            AddAngles(edge.A - origin, angles);
            AddAngles(edge.B - origin, angles);
        }

        for (var i = 0; i < circleSegments; i++)
            angles.Add(-MathF.PI + MathF.Tau * i / circleSegments);
        angles.Sort();

        vertices.Add(origin);
        var lastAngle = float.NegativeInfinity;
        foreach (var angle in angles)
        {
            // Adjacent tiles share corners. Cast each identical ray just once.
            if (angle == lastAngle)
                continue;
            lastAngle = angle;
            var direction = new Vector2(MathF.Cos(angle), MathF.Sin(angle));
            var distance = radius;
            foreach (var edge in localEdges)
                distance = RayDistance(origin, direction, edge, distance);
            vertices.Add(origin + direction * MathF.Max(0f, distance - 0.002f));
        }

        vertices.Add(vertices[1]);
        return true;
    }

    // Round just the camera translation. Otherwise a fractional pan changes which
    // rays collapse together, bending the edge all the way from a corner to the floor.
    internal static Matrix3x2 FanCamera(Matrix3x2 transform) => Matrix3x2.CreateTranslation(
        MathF.Floor(transform.M31 + 0.5f), MathF.Floor(transform.M32 + 0.5f));

    /// <summary>
    /// Clyde rounds each vertex to the target pixel grid. At a silhouette corner the near and
    /// far rays can swap angular order after rounding. A backwards triangle in an additive
    /// fan would light the same pixels three times. Keep the nearer boundary in each fold.
    /// Zero-length rays split the fan at the origin, preserving fully occluded sectors.
    /// </summary>
    internal static void SnapFan(ReadOnlySpan<Vector2> world, Matrix3x2 transform, List<Vector2> pixels)
    {
        pixels.Clear();
        if (world.Length < 5)
            return;
        var origin = Snap(world[0], transform);
        var winding = transform.GetDeterminant() < 0f ? -1f : 1f;
        pixels.Add(origin);
        for (var i = 1; i < world.Length - 1; i++)
        {
            var point = Snap(world[i], transform);
            var ray = point - origin;
            var keep = true;
            while (pixels.Count > 1)
            {
                var previous = pixels[^1] - origin;
                if (previous == ray)
                {
                    keep = false;
                    break;
                }
                if (Cross(previous, ray) * winding >= 0f)
                    break;
                if (previous.LengthSquared() <= ray.LengthSquared())
                {
                    keep = false;
                    break;
                }
                pixels.RemoveAt(pixels.Count - 1);
            }
            if (keep)
                pixels.Add(point);
        }

        // Handle the same subpixel inversion across the -pi/+pi seam.
        while (pixels.Count > 3 && Cross(pixels[^1] - origin, pixels[1] - origin) * winding < 0f)
        {
            pixels.RemoveAt(Vector2.DistanceSquared(pixels[1], origin) < Vector2.DistanceSquared(pixels[^1], origin)
                ? pixels.Count - 1 : 1);
        }
        if (pixels.Count > 3)
            pixels.Add(pixels[1]);
        else
            pixels.Clear();

        static Vector2 Snap(Vector2 p, Matrix3x2 m)
        {
            var v = Vector2.Transform(p, m);
            return new Vector2(MathF.Floor(v.X + 0.5f), MathF.Floor(v.Y + 0.5f));
        }
    }

    /// <summary>RMC fixtures occupy the adjacent open tile. Their native offset points into the mount.</summary>
    internal static Vector2 Facing(Vector2 position, Vector2 tileCenter, Vector2 fallback)
    {
        var intoRoom = tileCenter - position;
        return intoRoom.LengthSquared() > 0.0001f ? Vector2.Normalize(intoRoom) : fallback;
    }

    /// <summary>
    /// Some copies of the RMC tube are suspended over an open floor. An offset alone is not
    /// a mounting surface. Only use the mount normal when the back actually meets an edge.
    /// </summary>
    internal static Vector2 MountNormal(Vector2 point, Vector2 center, ReadOnlySpan<Edge> edges)
    {
        var facing = Facing(point, center, Vector2.Zero);
        if (facing == Vector2.Zero)
            return Vector2.Zero;
        foreach (ref readonly var edge in edges)
        {
            if (RayDistance(point, -facing, edge, 0.12f) < 0.12f)
                return facing;
        }
        return Vector2.Zero;
    }

    /// <summary>
    /// Reduce the extra light on the visible side of an occluder silhouette. The aperture
    /// narrows towards the lamp so the mounting wall does not hide a lamp head-on.
    /// Native FOV is still applied per pixel. This gain never reveals a hidden source.
    /// </summary>
    internal static float WallVisibility(Vector2 eye, Vector2 lamp, Vector2 facing, ReadOnlySpan<Vector2> corners)
    {
        var view = eye - lamp;
        var distance = view.Length();
        if (distance < 0.001f)
            return 1f;
        var ray = view / distance;
        var front = Vector2.Dot(view, facing);
        var clearance = Math.Clamp(front / Math.Min(0.52f, 0.16f + 0.08f * distance), 0f, 1f);
        if (clearance <= 0f)
            return 0f;
        foreach (var corner in corners)
        {
            var delta = corner - lamp;
            var along = Vector2.Dot(delta, ray);
            if (along < 0.1f || along >= distance)
                continue;
            var across = MathF.Abs(Cross(delta, ray));
            if (across >= 0.36f)
                continue;
            clearance = Math.Min(clearance, across / (0.025f + 0.335f * along / distance));
        }
        return clearance * clearance * (3f - 2f * clearance);
    }

    /// <summary>
    /// Certify the bright stripe separately from its halo. A side lamp at a wall end has
    /// space for the tube even when the full extra margin would exit through the corner.
    /// </summary>
    internal static float ReceiverExtent(Vector2 origin, Vector2 point, Vector2 axis, float span,
        ReadOnlySpan<Edge> edges)
    {
        var normal = new Vector2(-axis.Y, axis.X);
        var depth = Vector2.Dot(point - origin, normal);
        var guarded = point + normal * (MathF.Sign(depth) * 0.16f);
        if (ReceiverRouteIsSafe(origin, guarded, axis, span + 0.16f, edges))
            return span + 0.16f;
        return ReceiverRouteIsSafe(origin, guarded, axis, span, edges) ? span : 0f;
    }

    /// <summary>Project screen-up onto the floor away from the light, preserving the foot pivot.</summary>
    internal static Matrix3x2 ShadowProjection(Vector2 foot, Vector2 right, Vector2 up, Vector2 direction, float scale)
    {
        // Keep the basis continuous when a lamp crosses screen-horizontal.
        var lateral = new Vector2(-direction.Y, direction.X);
        var x = lateral * right.X + direction * (up.X * scale);
        var y = lateral * right.Y + direction * (up.Y * scale);
        var offset = foot - x * foot.X - y * foot.Y;
        return new Matrix3x2(x.X, x.Y, y.X, y.Y, offset.X, offset.Y);
    }

    // A finite lamp height gives short shadows underneath and a gradual
    // transition to a soft, limited reach without squashing the far silhouette.
    internal static float SolidLength(float distance, float height)
    {
        // At low angles cap the tilt to keep distant lamps from casting across
        // the whole room. A lamp directly overhead leaves only the footprint.
        return 2.25f * height * distance / MathF.Sqrt(distance * distance + 9f);
    }

    internal static float ShadowLength(float distance, float height, float groundReach)
    {
        var limit = groundReach > 0f ? groundReach : height * 1.8f;
        var transition = groundReach > 0f ? 1.65f : 3.4f;
        return limit * distance / MathF.Sqrt(distance * distance + transition * transition);
    }

    // Blocker B stores scalar coverage. Weight each lamp by the light lost from its
    // linear RGB contribution, so a dim blue indicator cannot cancel a white floodlight.
    internal static float ShadowLuminance(Color color)
    {
        var linear = Color.FromSrgb(color);
        return 0.2126f * linear.R + 0.7152f * linear.G + 0.0722f * linear.B;
    }

    /// <summary>Half-width of the penumbra in world units at the projected tip.</summary>
    internal static float ShadowPenumbra(Vector2 ray, Vector2 axis, float span, Vector2 halfSize,
        float distance, float length)
    {
        if (distance <= 0f || length <= 0f)
            return 0f;

        // The live RSI crop supplies the long axis and its half-length. Viewed end-on,
        // a tube presents its narrow thickness. A round emitter is invariant to rotation.
        var major = span > 0f ? span : MathF.Max(halfSize.X, halfSize.Y);
        var minor = MathF.Min(major, MathF.Min(halfSize.X, halfSize.Y));
        var along = Math.Clamp(Vector2.Dot(ray, axis), -1f, 1f);
        var widthSquared = major * major + (minor * minor - major * major) * along * along;
        // Similar triangles, regularized under the lamp. Limit the blur smoothly
        // to keep the nine samples inside the usable width of the silhouette.
        const float maximum = 0.16f;
        var spread = MathF.Max(0f, widthSquared) * length * length / (distance * distance + 0.16f);
        return MathF.Sqrt(spread / (1f + spread / (maximum * maximum)));
    }

    // Smooth range rolloff. Relative weights also leave room for ambient and other lamps.
    internal static float ShadowWeight(float distanceSquared, float radius, float energy)
    {
        if (radius <= 0f || energy <= 0f || distanceSquared >= radius * radius)
            return 0f;
        var fade = 1f - distanceSquared / (radius * radius);
        return energy * fade * fade / (1f + distanceSquared * 0.16f);
    }

    internal static float ShadowStrength(float weight, float total, float cutoff)
    {
        if (weight <= 0f || total <= 0f)
            return 0f;
        // All unobstructed lamps contribute fill, including those outside the draw
        // budget. Soften contested directions without erasing every equal-weight cast.
        var contrast = 0.45f + 0.55f * BudgetGain(weight, cutoff);
        return 0.57f * weight / (total + 0.11f) * contrast;
    }

    internal static float ShadowReach(Vector2 source, Vector2 origin, Vector2 foot, Vector2 direction,
        float requested, float halfWidth, ReadOnlySpan<Edge> edges)
    {
        var incoming = origin - source;
        var distance = incoming.Length();
        if (distance <= 0.001f)
            return 0f;
        incoming /= distance;
        var side = new Vector2(direction.Y, -direction.X) * halfWidth;
        var reach = requested;
        foreach (ref readonly var edge in edges)
        {
            if (RayDistance(source, incoming, edge, distance) < distance)
                return 0f;
            reach = RayDistance(foot, direction, edge, reach);
            reach = RayDistance(foot + side, direction, edge, reach);
            reach = RayDistance(foot - side, direction, edge, reach);
        }
        return reach;
    }

    private static void AddAngles(Vector2 delta, List<float> angles)
    {
        var angle = MathF.Atan2(delta.Y, delta.X);
        angles.Add(WrapAngle(angle - 0.0001f));
        angles.Add(angle);
        angles.Add(WrapAngle(angle + 0.0001f));
    }

    /// <summary>Direction into the open surface, from the area centroid of the clipped visibility fan.</summary>
    public static Vector2 SurfaceDirection(ReadOnlySpan<Vector2> vertices)
    {
        if (vertices.Length < 4)
            return Vector2.Zero;
        var origin = vertices[0];
        var moment = Vector2.Zero;
        var area = 0f;
        for (var i = 1; i < vertices.Length - 1; i++)
        {
            var a = vertices[i] - origin;
            var b = vertices[i + 1] - origin;
            var weight = MathF.Abs(Cross(a, b));
            moment += (a + b) * weight;
            area += weight;
        }
        if (area < 0.00001f)
            return Vector2.Zero;
        var centroid = moment / (area * 3f);
        return centroid.LengthSquared() > 0.0001f ? Vector2.Normalize(centroid) : Vector2.Zero;
    }

    private static float WrapAngle(float angle) => angle < -MathF.PI ? angle + MathF.Tau
        : angle >= MathF.PI ? angle - MathF.Tau : angle;

    public static float Pulse(float age, float duration)
    {
        if (!float.IsFinite(age) || !float.IsFinite(duration) || duration <= 0f || age < 0f || age >= duration)
            return 0f;
        var remaining = 1f - age / duration;
        return remaining * remaining;
    }
}
