using System.Numerics;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Presentation-only support placement. Simulation transforms are never moved.</summary>
public static class CMU3DScenePlacement
{
    /// <summary>Fit at the actual supported height, then verify the corrected pivot still has that height.</summary>
    public static bool TryRearWallOffset(CMU3DModelPrototype model, EntityUid source, Vector2 position, float yaw,
        IReadOnlyList<CMU3DSceneSurface> surfaces, IReadOnlyList<CMU3DSceneRearWall> walls, out Vector3 offset)
    {
        offset = Vector3.Zero;
        // The terminal's directional artwork cancels entity yaw, but its rear edge follows the saved facing.
        var partTurn = model.ID.StartsWith("CMU3DMapAIDesk", StringComparison.Ordinal)
            ? (int) MathF.Round(model.YawOffset / 90f)
            : 0;
        var height = Offset(model, source, position, surfaces, yaw);
        for (var attempt = 0; attempt < 4; attempt++)
        {
            var correction = Vector2.Zero;
            foreach (var wall in walls)
            {
                if (CMU3DSceneLayout.TryBackWallMountOffset(model.Parts, yaw, wall.Parts, wall.Yaw, wall.Delta,
                        out var candidate, heightOffset: height, partTurn: partTurn) && candidate.LengthSquared() > correction.LengthSquared())
                    correction = candidate;
            }
            var supportedHeight = Offset(model, source, position + correction, surfaces, yaw);
            if (MathF.Abs(supportedHeight - height) <= .00001f)
            {
                offset = new Vector3(correction, supportedHeight);
                return true;
            }
            height = supportedHeight;
        }
        // An oscillating support footprint must retain its original sprite, not an unsupported floating model.
        return false;
    }

    public static bool TrySurface(CMU3DModelPrototype model, EntityUid source, Vector2 position, float yaw,
        out CMU3DSceneSurface surface, IReadOnlyList<CMU3DModelPart>? resolvedParts = null)
    {
        surface = default;
        if (string.IsNullOrEmpty(model.SupportSurface) || model.SupportSurfaces.Length != 0)
            return false;
        return TryPartSurface(model.SupportSurface, resolvedParts ?? model.Parts, source, position, yaw, out surface);
    }

    public static void CollectSurfaces(CMU3DModelPrototype model, EntityUid source, Vector2 position, float yaw,
        List<CMU3DSceneSurface> surfaces, IReadOnlyList<CMU3DModelPart>? resolvedParts = null)
    {
        // CMU14 - a loose research laptop can share the closed safe's pivot.
        if (model.ID == "CMU3DSecureSafe" &&
            TryPartSurface("safe top", resolvedParts ?? model.Parts, source, position, yaw, out var safeTop))
            surfaces.Add(safeTop with { SafeTop = true });
        if (model.ID == "CMU3DMapCMChairComfyBeige" &&
            TryPartSurface("Seat pad fabric or finish", resolvedParts ?? model.Parts, source, position, yaw, out var seat))
            surfaces.Add(seat with { SeatPad = true });
        if (CMU3DLiveSceneSystem.StorageCrate(model.ID))
        {
            if (resolvedParts != null &&
                TryPartSurface("Exposed well floor", resolvedParts, source, position, yaw, out var well))
            {
                surfaces.Add(well);
                foreach (var part in resolvedParts)
                    if (part.Label is "Front lip" or "Back lip" or "Left side" or "Right side" &&
                        TryPartSurface(part.Label, resolvedParts, source, position, yaw, out var rim))
                        surfaces.Add(rim);
            }
            return;
        }
        if (model.CornerSupportRects.Count != 0)
        {
            var parts = resolvedParts ?? model.Parts;
            for (var index = 0; index < Math.Min(parts.Count, 4); index++)
            {
                var part = parts[index];
                if (part.Surface is not { } texture || !model.CornerSupportRects.TryGetValue(texture, out var rectangles))
                    continue;
                foreach (var rectangle in rectangles)
                    surfaces.Add(new CMU3DSceneSurface(source, position, yaw,
                        new Vector3(rectangle.BottomLeft, part.Min.Z), new Vector3(rectangle.TopRight, part.Max.Z)));
            }
            return;
        }
        if (model.SupportSurfaces.Length == 0)
        {
            if (TrySurface(model, source, position, yaw, out var surface, resolvedParts))
                surfaces.Add(surface);
            return;
        }
        if (!string.IsNullOrEmpty(model.SupportSurface) || model.ConnectToNeighbours)
            return;
        var initialCount = surfaces.Count;
        var labels = new HashSet<string>();
        foreach (var label in model.SupportSurfaces)
        {
            if (string.IsNullOrEmpty(label) || !labels.Add(label) ||
                !TryPartSurface(label, resolvedParts ?? model.Parts, source, position, yaw, out var surface))
            {
                surfaces.RemoveRange(initialCount, surfaces.Count - initialCount);
                return;
            }
            surfaces.Add(surface);
        }
    }

    private static bool TryPartSurface(string label, IReadOnlyList<CMU3DModelPart> parts,
        EntityUid source, Vector2 position, float yaw, out CMU3DSceneSurface surface)
    {
        surface = default;
        CMU3DModelPart? selected = null;
        foreach (var part in parts)
        {
            if (part.Label != label)
                continue;
            if (selected != null || !part.Valid || part.Shape != CMU3DPartShape.Box || part.Yaw != 0 || part.Pitch != 0)
                return false;
            selected = part;
        }
        if (selected == null || selected.Max.Z <= 0)
            return false;
        surface = new CMU3DSceneSurface(source, position, yaw, selected.Min, selected.Max);
        return true;
    }

    public static float Offset(CMU3DModelPrototype model, EntityUid source, Vector2 position,
        IReadOnlyList<CMU3DSceneSurface> surfaces, float yaw = 0, bool allowProbe = true,
        IReadOnlyList<CMU3DModelPart>? glassParts = null)
    {
        return OffsetWithSupport(model, source, position, surfaces, out _, yaw, allowProbe, glassParts);
    }

    internal static float OffsetWithSupport(CMU3DModelPrototype model, EntityUid source, Vector2 position,
        IReadOnlyList<CMU3DSceneSurface> surfaces, out EntityUid? support, float yaw = 0, bool allowProbe = true,
        IReadOnlyList<CMU3DModelPart>? glassParts = null)
    {
        support = null;
        if (model.Placement != "surface")
            return 0;
        var distance = float.PositiveInfinity;
        var footRadius=0f;
        if (glassParts!=null && model.ID is ("CMU3DRMCDrinkGlass" or "CMU3DMapPaperCup"))
        {
            foreach (var part in glassParts)
            {
                if (part.Label is ("heavy glass foot" or "Pressed paper base") && part.Shape==CMU3DPartShape.CylinderZ &&
                    part.Min.Z==0 && part.Min.X==-part.Max.X && part.Min.Y==-part.Max.Y && part.Pitch==0)
                    // The disk inside the portable 16-sided cap also lies inside the native cylinder.
                    footRadius=MathF.Min(part.Max.X,part.Max.Y)*MathF.Cos(MathF.PI/16);
            }
        }
        var selectedByFoot=false;
        Vector2? contact = null;
        if (allowProbe && model.ID == "CMU3DPlanetTowercapLog" && CMU3DSupportProbe.TryPoint(model, out var end))
            contact = position + new Vector2(MathF.Cos(yaw)*end.X-MathF.Sin(yaw)*end.Y,
                MathF.Sin(yaw)*end.X+MathF.Cos(yaw)*end.Y);
        if (allowProbe && model.ID.StartsWith("CMU3DHunterShelfCounter", StringComparison.Ordinal) &&
            TryPartSurface("Counter contact", model.Parts, source, position, yaw, out var counter) && counter.Min.Z == 0)
        {
            var center = (counter.Min + counter.Max) / 2;
            contact = position + new Vector2(MathF.Cos(yaw) * center.X - MathF.Sin(yaw) * center.Y,
                MathF.Sin(yaw) * center.X + MathF.Cos(yaw) * center.Y);
        }
        CMU3DSceneSurface? selected = null;
        foreach (var surface in surfaces)
        {
            if (surface.SafeTop && (model.ID != "CMU3DMapResearchLaptop" || surface.Position != position))
                continue;
            if (surface.SeatPad && (model.ID != "CMU3DPlanetTrashEatBar" || surface.Position != position))
                continue;
            if (surface.Source == source)
                continue;
            var delta = position - surface.Position;
            var cosine = MathF.Cos(surface.Yaw);
            var sine = MathF.Sin(surface.Yaw);
            var local = new Vector2(cosine * delta.X + sine * delta.Y, -sine * delta.X + cosine * delta.Y);
            var byFoot=local.X<surface.Min.X || local.X>surface.Max.X || local.Y<surface.Min.Y || local.Y>surface.Max.Y;
            if (byFoot && contact is {} cutEnd)
            {
                var tip = cutEnd-surface.Position;
                var u = cosine*tip.X+sine*tip.Y;
                var v = -sine*tip.X+cosine*tip.Y;
                byFoot = u<surface.Min.X || u>surface.Max.X || v<surface.Min.Y || v>surface.Max.Y;
            }
            if (byFoot)
            {
                if (footRadius==0 || selected!=null && !selectedByFoot)
                    continue;
                var closest=Vector2.Clamp(local,new Vector2(surface.Min.X,surface.Min.Y),new Vector2(surface.Max.X,surface.Max.Y));
                if (Vector2.DistanceSquared(closest,local)>=footRadius*footRadius)
                    continue;
            }
            var candidate = delta.LengthSquared();
            if (byFoot==selectedByFoot && (candidate > distance || candidate == distance && selected is { } previous &&
                (surface.Source.CompareTo(previous.Source) > 0 ||
                 surface.Source == previous.Source && surface.Max.Z <= previous.Max.Z)))
                continue;
            selected = surface;
            selectedByFoot=byFoot;
            distance = candidate;
        }
        if (selected == null)
        {
            if (allowProbe && float.IsFinite(yaw) && CMU3DSupportProbe.TryPoint(model, out var point))
            {
                var c = MathF.Cos(yaw);
                var s = MathF.Sin(yaw);
                var rotated = new Vector2(c * point.X - s * point.Y, s * point.X + c * point.Y);
                return OffsetWithSupport(model, source, position + rotated, surfaces, out support, yaw, false);
            }
            return 0;
        }
        var bottom = float.PositiveInfinity;
        foreach (var part in model.Parts)
        {
            if (part.Valid)
            {
                part.Bounds(out var min, out _);
                bottom = Math.Min(bottom, min.Z);
            }
        }
        if (!float.IsFinite(bottom))
            return 0;
        support = selected.Value.Source;
        return selected.Value.Max.Z - bottom + 0.002f;
    }
}

public readonly record struct CMU3DSceneSurface(EntityUid Source, Vector2 Position, float Yaw, Vector3 Min, Vector3 Max)
{
    public bool SafeTop { get; init; }
    public bool SeatPad { get; init; }
}

public readonly record struct CMU3DSceneRearWall(IReadOnlyList<CMU3DModelPart> Parts, float Yaw, Vector2 Delta);
