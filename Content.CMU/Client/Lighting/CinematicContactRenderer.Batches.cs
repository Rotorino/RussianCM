using System.Numerics;
using System.Runtime.InteropServices;
using Robust.Client.Graphics;

namespace Content.Client.CMU14.Lighting;

internal sealed partial class CinematicContactRenderer
{
    private sealed class VolumeBatch(int page, int source)
    {
        public readonly int Page = page;
        public readonly int Source = source;
        public readonly List<DrawVertexUV2DColor> Vertices = new(24);
    }

    private readonly List<VolumeBatch> _activeBatches = new();
    private readonly Dictionary<(int, int), VolumeBatch> _batches = new();
    private readonly CinematicShaderPool _volumeShaders;
    internal int BatchCount => _frame.Controls.Contacts ? _activeBatches.Count + _groups.Count : 0;
    internal int BatchedCount { get; private set; }

    // The scalar and batched paths sample the same extruded mask. Only group
    // identical transforms; offset or downscaled sprites need their own UV basis.
    private bool BatchSolids => _casters.Count >= 8;

    private bool CanBatch(in Caster caster, in Pose pose) =>
        BatchSolids && pose.Flat && pose.Pivot == Vector2.Zero
        && pose.Foot == caster.Origin && pose.Scale == EyeManager.PixelsPerMeter;

    private void QueueVolume(in Caster caster, in Prepared prepared)
    {
        BatchedCount++;
        var pose = prepared.Pose;
        var slot = prepared.Slot;
        AddVolume(slot, caster.Origin, pose, -1, pose.Strength, Vector2.Zero, 0f);
        for (var i = prepared.Start; i < prepared.End; i++)
        {
            var cast = _projections[i];
            AddVolume(slot, caster.Origin, pose, cast.Source, cast.Strength, cast.Direction * cast.Reach, cast.Penumbra);
        }
    }

    private void AddVolume(int slot, Vector2 origin, in Pose pose, int source,
        float strength, Vector2 travel, float penumbra)
    {
        var page = slot / PageSize;
        if (!_batches.TryGetValue((page, source), out var batch))
            _batches.Add((page, source), batch = new VolumeBatch(page, source));
        var vertices = batch.Vertices;
        if (vertices.Count == 0)
            _activeBatches.Add(batch);

        var data = new Color((float) slot, pose.PhysicalHeight, strength, penumbra);
        var extent = new Vector2(pose.Span);
        var lo = origin - extent + Vector2.Min(travel, Vector2.Zero);
        var hi = origin + extent + Vector2.Max(travel, Vector2.Zero);
        AppendQuad(vertices, lo, hi, origin, travel, data);
    }

    private static void AppendQuad(List<DrawVertexUV2DColor> vertices, Vector2 lo, Vector2 hi,
        Vector2 origin, Vector2 travel, Color data)
    {
        var a = new DrawVertexUV2DColor(lo, travel, data) { UV2 = origin };
        var c = new DrawVertexUV2DColor(hi, travel, data) { UV2 = origin };
        vertices.Add(a);
        vertices.Add(new DrawVertexUV2DColor(new Vector2(hi.X, lo.Y), travel, data) { UV2 = origin });
        vertices.Add(c);
        vertices.Add(c);
        vertices.Add(new DrawVertexUV2DColor(new Vector2(lo.X, hi.Y), travel, data) { UV2 = origin });
        vertices.Add(a);
    }

    // Only group exact matches. The parts are immutable between Prepare and
    // Draw, and the table is cleared before the next Prepare mutates any cell.
    private readonly record struct GroupKey(int Source, Vector2 Axis, AtlasCell Cell, int Count)
    {
        // A turret never touches the ground. Share its chassis contact pass
        // across different gun angles, but preserve exact yaw for every lamp.
        public bool Equals(GroupKey other) =>
            Source == other.Source && Axis == other.Axis && Count == other.Count
            && (Source < 0 || Cell.Vehicle == other.Cell.Vehicle || Cell.Vehicle?.Turret == other.Cell.Vehicle?.Turret)
            && Cell.Parts.AsSpan(0, Count).SequenceEqual(other.Cell.Parts.AsSpan(0, Count));

        public override int GetHashCode()
        {
            var hash = HashCode.Combine(Source, Axis, Count, Cell.Parts[0]);
            return Source >= 0 && Cell.Vehicle is { } vehicle ? HashCode.Combine(hash, vehicle.Turret) : hash;
        }
    }

    private readonly Dictionary<GroupKey, int> _groups = new();
    private readonly List<List<DrawVertexUV2DColor>> _groupVertices = new();

    private void SubmitSolid(int index, AtlasCell cell, in SolidBinding binding, int source, Box2 area)
    {
        if (!BatchSolids)
        {
            var shader = BindSolid(index, cell, binding);
            if (source >= 0)
                _frame.BindSource(shader, _frame.Sources[source]);
            _frame.Handle.DrawRect(area, Color.White);
            return;
        }

        var key = new GroupKey(source, binding.Axis, cell, binding.Count);
        if (!_groups.TryGetValue(key, out var group))
        {
            group = _groups.Count;
            _groups.Add(key, group);
            if (_groupVertices.Count == group)
                _groupVertices.Add(new List<DrawVertexUV2DColor>(24));
            _groupVertices[group].Clear();
        }
        if (source < 0)
            BatchedCount++;
        var side = new Vector2(-binding.Axis.Y, binding.Axis.X);
        var axis = new Vector2(Vector2.Dot(binding.Direction, binding.Axis), Vector2.Dot(binding.Direction, side));
        AppendQuad(_groupVertices[group], area.BottomLeft, area.TopRight, binding.Origin, axis * binding.Slope,
            new Color(binding.Owner, binding.Strength, binding.Reach, binding.Penumbra));
    }

    private void DrawSolidGroups()
    {
        foreach (var (key, index) in _groups)
        {
            var cell = key.Cell;
            var turret = key.Source < 0 ? default : cell.Vehicle?.Turret ?? default;
            var height = turret.Shape.W;
            for (var i = 0; i < key.Count; i++)
                height = Math.Max(height, cell.Parts[i].Max.Z);
            var lamp = key.Source < 0 ? 0f : OwnerId(_frame.Sources[key.Source].Uid);
            var binding = new SolidBinding(default, default, 0f, height, 0f, 0f, 0f,
                key.Count, cell.Parts[0].Round, 0f, lamp, key.Axis, true, turret);
            var shader = BindSolid(index, cell, binding);
            if (key.Source >= 0)
                _frame.BindSource(shader, _frame.Sources[key.Source]);
            var vertices = CollectionsMarshal.AsSpan(_groupVertices[index]);
            while (!vertices.IsEmpty)
            {
                var count = Math.Min(6 * 512, vertices.Length);
                _frame.Handle.DrawPrimitives(DrawPrimitiveTopology.TriangleList, Texture.White, vertices[..count]);
                vertices = vertices[count..];
            }
        }
    }

    private void DrawVolumes()
    {
        // Only the primitive's texture changes between pages. All uniforms are
        // identical for a given source for the duration of the render callback.
        foreach (var batch in _activeBatches)
        {
            var shader = _volumeShaders.Get(batch.Source + 1);
            _frame.BindFrame(shader);
            shader.SetParameter("body_texture", _bodies);
            shader.SetParameter("atlas_layout", new Vector4(Columns, Cell, PageSize, EyeManager.PixelsPerMeter));
            var lamp = 0f;
            if (batch.Source >= 0)
            {
                var light = _frame.Sources[batch.Source];
                _frame.BindSource(shader, light);
                lamp = OwnerId(light.Uid);
            }
            else
                shader.SetParameter("light_mask", Texture.White);
            shader.SetParameter("lamp_id", lamp);
            _frame.Handle.UseShader(shader);
            _frame.Handle.DrawPrimitives(DrawPrimitiveTopology.TriangleList, AtlasFor(batch.Page * PageSize),
                CollectionsMarshal.AsSpan(batch.Vertices));
        }
    }
}
