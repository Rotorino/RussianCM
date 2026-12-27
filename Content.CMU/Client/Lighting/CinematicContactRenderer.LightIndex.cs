using System.Numerics;
using System.Runtime.InteropServices;
using Edge = Content.Client.CMU14.Lighting.CinematicLightingGeometry.Edge;

namespace Content.Client.CMU14.Lighting;

internal sealed partial class CinematicContactRenderer
{
    // Only values consumed by the projection solver belong here. Camera score and
    // shader-only colour/mask controls are bound to the current frame at draw time.
    internal readonly record struct LampShape(Vector2 Position, Vector2 Base, float Radius, float Power,
        Vector2 MountNormal, Vector2 Axis, float Span, Vector2 HalfSize);

    /// <summary>
    /// A stable bit per active lamp (the highest preset has 64 sources). Caster count
    /// is independent of this limit. Grid bins contain the union of lamp range AABBs.
    /// </summary>
    internal sealed class ShadowLightIndex
    {
        private const int Capacity = 64;
        private readonly Dictionary<EntityUid, int> _slots = new(Capacity);
        private readonly Dictionary<Vector2i, ulong> _bins = new();
        private readonly Lamp[] _lamps = new Lamp[Capacity];
        private ulong _active;
        private ulong _retained;
        private bool _rebuild;

        internal sealed class Lamp
        {
            public EntityUid Uid;
            public int Frame;
            public LampShape Shape;
            public readonly List<Edge> Edges = new();
        }

        internal ulong Changed { get; private set; }
        internal Lamp this[int slot] => _lamps[slot];

        private static Vector2i Bin(Vector2 point) =>
            new((int) MathF.Floor(point.X / 4f), (int) MathF.Floor(point.Y / 4f));

        internal static int Take(ref ulong mask)
        {
            var index = BitOperations.TrailingZeroCount(mask);
            mask &= mask - 1;
            return index;
        }

        // Reserve continuing UIDs first, so a full viewport can replace all lights
        // at once without borrowing an active bit from a later entry.
        internal void Retain(EntityUid uid)
        {
            if (_slots.TryGetValue(uid, out var slot))
                _retained |= 1UL << slot;
        }

        internal void Prune()
        {
            Changed = _active & ~_retained;
            var removed = Changed;
            while (removed != 0)
                _slots.Remove(_lamps[Take(ref removed)].Uid);
            _rebuild = Changed != 0;
            _active = _retained;
            _retained = 0;
        }

        internal void Update(EntityUid uid, int frame, in LampShape shape, List<Edge> edges)
        {
            if (!_slots.TryGetValue(uid, out var slot))
            {
                slot = BitOperations.TrailingZeroCount(~_active);
                _slots.Add(uid, slot);
                _active |= 1UL << slot;
                Changed |= 1UL << slot;
                _rebuild = true;
            }

            var lamp = _lamps[slot] ??= new Lamp();
            lamp.Uid = uid;
            lamp.Frame = frame;
            if (lamp.Shape != shape)
            {
                // Sub-cell motion changes projections, but the broad phase can
                // stay intact until the lamp's bounding box crosses a bin edge.
                if (!_rebuild && (lamp.Shape.Position != shape.Position || lamp.Shape.Radius != shape.Radius))
                {
                    var oldRadius = new Vector2(lamp.Shape.Radius);
                    var radius = new Vector2(shape.Radius);
                    _rebuild = Bin(lamp.Shape.Position - oldRadius) != Bin(shape.Position - radius)
                        || Bin(lamp.Shape.Position + oldRadius) != Bin(shape.Position + radius);
                }
                lamp.Shape = shape;
                Changed |= 1UL << slot;
            }

            // Mesh.Edges is mutable. Compare its contents, not the reference or
            // the hash of every wall visible to the camera.
            if (!CollectionsMarshal.AsSpan(edges).SequenceEqual(CollectionsMarshal.AsSpan(lamp.Edges)))
            {
                lamp.Edges.Clear();
                lamp.Edges.AddRange(edges);
                Changed |= 1UL << slot;
            }
        }

        internal void Finish()
        {
            if (!_rebuild)
                return;
            _bins.Clear();
            var active = _active;
            while (active != 0)
            {
                var slot = Take(ref active);
                var shape = _lamps[slot].Shape;
                var radius = new Vector2(shape.Radius);
                var min = Bin(shape.Position - radius);
                var max = Bin(shape.Position + radius);
                for (var x = min.X; x <= max.X; x++)
                for (var y = min.Y; y <= max.Y; y++)
                {
                    var bin = new Vector2i(x, y);
                    _bins[bin] = _bins.GetValueOrDefault(bin) | (1UL << slot);
                }
            }
        }

        internal ulong Nearby(Vector2 origin)
        {
            var candidates = _bins.GetValueOrDefault(Bin(origin));
            var mask = 0UL;
            while (candidates != 0)
            {
                var slot = Take(ref candidates);
                var lamp = _lamps[slot].Shape;
                if (Vector2.DistanceSquared(origin, lamp.Position) < lamp.Radius * lamp.Radius)
                    mask |= 1UL << slot;
            }
            return mask;
        }
    }
}
