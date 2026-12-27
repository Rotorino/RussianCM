using System.Numerics;
using Content.Shared.CMU14.TacticalMap.Reconstruction;
using Robust.Client.Graphics;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.Lighting;

internal sealed partial class CinematicContactRenderer
{
    private CinematicShaderPool _solidShaders = default!;
    private SolidBinding?[] _solidBindings = default!;
    private SolidPart[] _boundParts = default!;
    private static readonly string[] PartMin =
        ["part_min0", "part_min1", "part_min2", "part_min3", "part_min4", "part_min5", "part_min6", "part_min7"];
    private static readonly string[] PartMax =
        ["part_max0", "part_max1", "part_max2", "part_max3", "part_max4", "part_max5", "part_max6", "part_max7"];

    private readonly record struct SolidBinding(Vector2 Origin, Vector2 Direction, float Strength, float Height,
        float Slope, float Reach, float Penumbra, int Count, bool Round, float Owner, float Lamp, Vector2 Axis,
        bool Batch = false, TurretShape Turret = default);

    private void InitializeSolids(IPrototypeManager prototypes)
    {
        _solidShaders = new CinematicShaderPool(prototypes.Index<ShaderPrototype>("CMUCinematicSolid"), _bindings.Length, initializeLightMask: true);
        _solidBindings = new SolidBinding?[_bindings.Length];
        _boundParts = new SolidPart[_bindings.Length * PartMin.Length];
    }

    private Pose PrepareSolid(AtlasCell cell, in Caster caster, in Pose pose)
    {
        if (UsesLocalAxes(_entities, caster.Uid))
            return PrepareVehicle(cell, caster, pose);

        cell.Vehicle = null;
        // Ordinary inventory items always use the extruded silhouette. Chairs
        // can keep ItemComponent while unfolded and still require their model.
        if (caster.Item && !_entities.HasComponent<CMUReconFurnitureComponent>(caster.Uid))
            return pose;

        cell.PartCount = GetSolids(_entities, caster.Uid, caster.Rotation, caster.Rail, pose.Height, pose.Size, cell.Parts, localVehicle: true);
        if (cell.PartCount == 0)
            return pose;

        var min = cell.Parts[0].Min;
        var max = cell.Parts[0].Max;
        for (var i = 1; i < cell.PartCount; i++)
        {
            min = Vector3.Min(min, cell.Parts[i].Min);
            max = Vector3.Max(max, cell.Parts[i].Max);
        }

        return pose with
        {
            SolidAxis = Vector2.UnitX,
            SolidBounds = new Box2(min.X, min.Y, max.X, max.Y),
            PhysicalHeight = max.Z,
        };
    }

    // At floor level supportShadow fades out completely at 0.10 m.
    // Keep the original order for all remaining parts, including legs after seats.
    internal static int ContactPartCount(ReadOnlySpan<SolidPart> parts)
    {
        var count = parts.Length;
        while (count > 0 && parts[count - 1].Min.Z >= 0.10f)
            count--;
        return count;
    }

    // One union of the projected parts per source. The GPU intersects the shape
    // at the height of the actual receiver pixel, independently for each lamp.
    private void DrawSolid(in Caster caster, in Prepared prepared)
    {
        var pose = prepared.Pose;
        var cell = _cells[prepared.Slot];
        var baseShape = pose.SolidBounds.Translated(caster.Origin);
        var supports = ContactPartCount(cell.Parts.AsSpan(0, cell.PartCount));
        var contact = new SolidBinding(caster.Origin, Vector2.UnitX, pose.Strength,
            pose.PhysicalHeight, 0f, 0f, 0f, supports, cell.Parts[0].Round,
            ReceiverId(prepared.Slot), 0f, pose.SolidAxis);

        if (!BatchSolids)
            _frame.SetWorldTransform(Matrix3x2.Identity);
        var index = prepared.Slot * _lights.Length;
        if (supports > 0)
        {
            var footprint = cell.Vehicle?.Contact.Translated(caster.Origin) ?? baseShape;
            SubmitSolid(index, cell, contact, -1, footprint.Enlarged(0.08f));
        }
        for (var i = prepared.Start; i < prepared.End; i++)
        {
            var cast = _projections[i];
            var binding = contact with
            {
                Count = cell.PartCount,
                Turret = cell.Vehicle?.Turret ?? default,
                Direction = cast.Direction,
                Slope = cast.Length / pose.PhysicalHeight,
                Reach = cast.Reach,
                Penumbra = cast.Penumbra,
                Strength = cast.Strength,
                // Batched quads share the source lookup in DrawSolidGroups.
                Lamp = BatchSolids ? 0f : OwnerId(_frame.Sources[cast.Source].Uid),
            };
            var delta = cast.Direction * cast.Length;
            var area = Box2.CenteredAround(baseShape.Center + delta * 0.5f, baseShape.Size + Vector2.Abs(delta));
            SubmitSolid(index + 1 + i - prepared.Start, cell, binding, cast.Source,
                area.Enlarged(cast.Penumbra + 0.035f));
        }
    }

    private ShaderInstance BindSolid(int index, AtlasCell cell, in SolidBinding binding)
    {
        var shader = _solidShaders.Get(index);
        _frame.BindFrame(shader);
        var old = _solidBindings[index];
        if (old != binding)
        {
            _solidBindings[index] = binding;
            // Body texture replacement invalidates all slots in Render. Batch
            // vertices carry per-caster parameters, so yaw alone changes one uniform.
            if (old == null)
                shader.SetParameter("body_texture", _bodies);
            if (old?.Batch != binding.Batch)
                shader.SetParameter("batched_solid", binding.Batch);
            if (old?.Axis != binding.Axis)
                shader.SetParameter("solid_axis", binding.Axis);
            if (!binding.Batch)
            {
                // A slot can switch from a batch back to a scalar when the camera moves.
                var reset = old == null || old.Value.Batch;
                if (reset || old?.Origin != binding.Origin)
                    shader.SetParameter("contact_origin", binding.Origin);
                if (reset || old?.Direction != binding.Direction || old?.Axis != binding.Axis)
                {
                    var side = new Vector2(-binding.Axis.Y, binding.Axis.X);
                    shader.SetParameter("uniform_axis", new Vector2(Vector2.Dot(binding.Direction, binding.Axis),
                        Vector2.Dot(binding.Direction, side)));
                }
                if (reset || old?.Slope != binding.Slope)
                    shader.SetParameter("uniform_slope", binding.Slope);
                if (reset || old?.Reach != binding.Reach)
                    shader.SetParameter("shadow_reach", binding.Reach);
                if (reset || old?.Penumbra != binding.Penumbra)
                    shader.SetParameter("uniform_penumbra", binding.Penumbra);
                if (reset || old?.Strength != binding.Strength)
                    shader.SetParameter("contact_strength", binding.Strength);
                if (reset || old?.Owner != binding.Owner)
                    shader.SetParameter("owner_id", binding.Owner);
            }
            if (old?.Height != binding.Height)
                shader.SetParameter("solid_height", binding.Height);
            if (old?.Lamp != binding.Lamp)
                shader.SetParameter("lamp_id", binding.Lamp);
            if (old?.Count != binding.Count)
                shader.SetParameter("part_count", binding.Count);
            if (old?.Round != binding.Round)
                shader.SetParameter("round_body", binding.Round);
            if (old?.Turret.Pose != binding.Turret.Pose)
                shader.SetParameter("turret_pose", binding.Turret.Pose);
            if (old?.Turret.Shape != binding.Turret.Shape)
                shader.SetParameter("turret_shape", binding.Turret.Shape);
            if (old?.Turret.Barrel != binding.Turret.Barrel)
                shader.SetParameter("barrel_size", binding.Turret.Barrel);
        }
        for (var i = 0; i < binding.Count; i++)
        {
            ref var part = ref _boundParts[index * PartMin.Length + i];
            if (old != null && part == cell.Parts[i])
                continue;
            part = cell.Parts[i];
            shader.SetParameter(PartMin[i], part.Min);
            shader.SetParameter(PartMax[i], part.Max);
        }
        _frame.Handle.UseShader(shader);
        return shader;
    }
}
