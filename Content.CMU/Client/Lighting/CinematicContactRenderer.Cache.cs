using System.Numerics;
using Robust.Client.Graphics;
using Robust.Shared.Map;

namespace Content.Client.CMU14.Lighting;

internal sealed partial class CinematicContactRenderer
{
    internal int AtlasUpdates { get; private set; }
    internal int ProjectionBuilds { get; private set; }

    private AtlasCell[] _cells;
    private int[] _slots;
    private readonly Dictionary<EntityUid, int> _owners = new();
    private readonly ShaderInstance _erase;
    private IRenderTexture? _target;
    private MapId _map;
    private bool _reset;

    // Only the layers actually drawn into the cell matter. A moving sprite can keep
    // its silhouette, but a new RSI frame, direction, equipment or scale changes it.
    private readonly record struct MaskBinding(Vector4 Corners, Vector4 Profile);
    private readonly record struct MaskLayer(Texture Texture, Matrix3x2 Transform, Box2 Rect, MaskBinding Binding);
    private readonly record struct ProjectionKey(Vector2 Origin, Vector2 Foot, float Width, float Height, float Reach, float Strength, Box2 SolidBounds);

    private sealed class AtlasCell(int lights)
    {
        public EntityUid Owner;
        public bool Claimed;
        public bool Dirty;
        public readonly SolidPart[] Parts = new SolidPart[8];
        public int PartCount;
        public VehicleModel? Vehicle;
        public Box2 FrameBounds;
        public readonly List<MaskLayer> Layers = new(4);
        public readonly Projection[] Light = new Projection[lights];
        public ProjectionKey Key;
        public ulong LightMask;
        public int Count = -1;

        public void Release()
        {
            Owner = default;
            Vehicle = null;
            Layers.Clear();
            Count = -1;
            Claimed = Dirty = false;
        }
    }

    // Retain a slot by entity, independently of its distance rank. An abandoned
    // slot isn't sampled. It is erased before the next occupant writes to it.
    private void AssignCells()
    {
        foreach (var cell in _cells)
            cell.Claimed = false;
        for (var i = 0; i < _casters.Count; i++)
        {
            _slots[i] = -1;
            if (!_owners.TryGetValue(_casters[i].Uid, out var slot))
                continue;
            _slots[i] = slot;
            _cells[slot].Claimed = true;
        }

        foreach (var cell in _cells)
        {
            if (cell.Claimed || cell.Owner == default)
                continue;
            _owners.Remove(cell.Owner);
            cell.Release();
        }

        var next = 0;
        for (var i = 0; i < _casters.Count; i++)
        {
            if (_slots[i] >= 0)
                continue;
            while (_cells[next].Claimed)
                next++;
            var owner = _casters[i].Uid;
            _slots[i] = next;
            _cells[next].Owner = owner;
            _owners.Add(owner, next++);
        }
    }

    private void DrawAtlas()
    {
        var end = (_page + 1) * PageSize;
        for (var slot = _page * PageSize; slot < end; slot++)
        {
            var cell = _cells[slot];
            if (!cell.Dirty)
                continue;
            if (!_reset)
            {
                _frame.Handle.UseShader(_erase);
                _frame.Handle.SetTransform(Matrix3x2.Identity);
                _frame.Handle.DrawTextureRect(Texture.White,
                    Box2.CenteredAround(CellCenter(slot), new Vector2(Cell)), Color.White);
            }
            foreach (var layer in cell.Layers)
            {
                var used = _usedLayers++;
                if (used == _maskBindings.Length)
                    Array.Resize(ref _maskBindings, used * 2);
                var shader = _masks.Get(used);
                var previous = _maskBindings[used];
                if (previous == null)
                    shader.SetParameter("erase_cell", false);
                if (previous?.Corners != layer.Binding.Corners)
                    shader.SetParameter("frame_corners", layer.Binding.Corners);
                if (previous?.Profile != layer.Binding.Profile)
                    shader.SetParameter("body_section", layer.Binding.Profile);
                _maskBindings[used] = layer.Binding;
                _frame.Handle.UseShader(shader);
                _frame.Handle.SetTransform(layer.Transform);
                _frame.Handle.DrawTextureRect(layer.Texture, layer.Rect, Color.White);
            }
            cell.Dirty = false;
        }
    }

    // Projection.Source in a cell is a stable lamp slot. Remap only the three or
    // four selected slots to current frame indices before passing them to Draw.
    private void Project(AtlasCell cell, in Caster caster, in Pose pose)
    {
        var key = new ProjectionKey(caster.Origin, pose.Foot, pose.Size.X, pose.PhysicalHeight, pose.GroundReach,
            pose.Strength, pose.SolidBounds);
        var nearby = _lampIndex.Nearby(caster.Origin);
        if (cell.Count < 0 || cell.Key != key || cell.LightMask != nearby || (_lampIndex.Changed & nearby) != 0)
        {
            ProjectionBuilds++;
            cell.Key = key;
            cell.LightMask = nearby;
            cell.Count = FindLights(caster, pose, nearby, cell.Light);
        }

        for (var i = 0; i < cell.Count; i++)
        {
            var projection = cell.Light[i];
            _projections.Add(projection with { Source = _lampIndex[projection.Source].Frame });
        }
    }
}
