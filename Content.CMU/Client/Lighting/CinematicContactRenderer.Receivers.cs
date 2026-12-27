using System.Numerics;
using System.Runtime.InteropServices;
using Content.Shared.Placeable;
using Robust.Client.Graphics;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.Lighting;

internal sealed partial class CinematicContactRenderer
{
    private ShaderInstance _receiverShader = default!;
    private readonly List<ReceiverOrder> _receiverOrder = new(PageSize);
    // A contiguous run cannot exceed one page, regardless of total visible bodies.
    private readonly DrawVertexUV2DColor[] _receiverVertices = new DrawVertexUV2DColor[PageSize * 6];
    private Action _drawReceiverBatch = default!;

    private void InitializeReceivers(IPrototypeManager prototypes)
    {
        _receiverShader = prototypes.Index<ShaderPrototype>("CMUCinematicBodyHeight").InstanceUnique();
        _drawReceiverBatch = DrawReceiverBatch;
    }

    private void DisposeReceivers() => _receiverShader.Dispose();

    // The atlas can stay unchanged while the camera, a sprite's position or FOV
    // changes. Always clear the screen-space map, even when the last body leaves.
    private void DrawReceivers(IRenderTexture target) =>
        _frame.Render(target, _drawReceiverBatch, CinematicRenderContext.ClearColor);

    private void DrawReceiverBatch()
    {
        var view = _frame.Viewport;
        var eye = view.Eye!;
        var transforms = _entities.GetEntityQuery<TransformComponent>();
        EntityUid? previousGrid = null;
        var snap = Vector2.Zero;
        var casters = CollectionsMarshal.AsSpan(_casters);
        _receiverOrder.Clear();
        for (var i = 0; i < casters.Length; i++)
        {
            if (!_prepared[i].Masked)
                continue;

            ref readonly var caster = ref casters[i];
            var grid = transforms.GetComponent(caster.Uid).GridUid;
            if (previousGrid != grid)
            {
                previousGrid = grid;
                snap = grid is { } uid && transforms.TryGetComponent(uid, out var xform)
                    ? ReceiverGridOffset(xform.LocalPosition, eye.Position.Position + eye.Offset,
                        eye.Rotation, eye.Scale * view.RenderScale, view.Size)
                    : Vector2.Zero;
            }

            var sprite = caster.Sprite;
            var bounds = _sprites.CalculateBounds((caster.Uid, sprite), caster.Origin + snap, caster.Rotation, eye.Rotation);
            var bottom = _frame.WorldToTarget.TransformBox(bounds).Top;
            _receiverOrder.Add(new ReceiverOrder(i, sprite.DrawDepth, sprite.RenderOrder, bottom, caster.Uid, snap));
        }
        if (_receiverOrder.Count == 0)
            return;

        // Sort across all pages first. Switching textures may split a batch,
        // but must never reorder a foreground sprite behind its neighbour.
        var order = CollectionsMarshal.AsSpan(_receiverOrder);
        order.Sort();
        _frame.BindFrame(_receiverShader);
        _frame.Handle.UseShader(_receiverShader);
        var next = 0;
        while (next < order.Length)
        {
            var first = _prepared[order[next].Index].Slot;
            var used = 0;
            do
            {
                ref readonly var entry = ref order[next++];
                AddReceiver(casters[entry.Index], _prepared[entry.Index], entry.Snap, _receiverVertices.AsSpan(used, 6));
                used += 6;
            } while (next < order.Length && _prepared[order[next].Index].Slot / PageSize == first / PageSize);

            _frame.Handle.DrawPrimitives(DrawPrimitiveTopology.TriangleList, AtlasFor(first), _receiverVertices.AsSpan(0, used));
        }
    }

    // Clyde snaps the sprite tree's grid origin once, before individual sprites
    // are drawn. Keep the correction out of FOV tests and cached world poses.
    internal static Vector2 ReceiverGridOffset(Vector2 grid, Vector2 view, Angle rotation, Vector2 scale, Vector2 size)
    {
        var pixels = scale * new Vector2(EyeManager.PixelsPerMeter, -EyeManager.PixelsPerMeter);
        var screen = rotation.RotateVec(grid - view) * pixels + size * 0.5f;
        return (-rotation).RotateVec((screen.Rounded() - screen) / pixels);
    }

    // Zero denotes the floor. Use the global slot so the same cell on two
    // different atlas pages never shares an owner within the 16-bit ID range.
    internal static float ReceiverId(int slot) => slot % ushort.MaxValue + 1;

    internal static Color ReceiverVertex(int slot, float height, float ramp)
    {
        var id = (int) ReceiverId(slot);
        return new Color((id & 255) / 255f, height / 4f, (id >> 8) / 255f, ramp);
    }

    private void AddReceiver(in Caster caster, in Prepared prepared, Vector2 snap, Span<DrawVertexUV2DColor> vertices)
    {
        var cell = _cells[prepared.Slot];
        var pose = prepared.Pose;
        // StageSilhouette already rejected layers outside this cell's inset.
        // Bound the quad to the staged frames instead of sampling all 80x80 texels.
        var bounds = cell.FrameBounds;

        // The atlas was drawn in top-left pixel coordinates. Undo that flip,
        // then invert the same pivot and pixel scale used by the flat projection.
        var lo = new Vector2(MathF.Floor(bounds.Left), AtlasSize.Y - MathF.Ceiling(bounds.Top));
        var hi = new Vector2(MathF.Ceiling(bounds.Right), AtlasSize.Y - MathF.Floor(bounds.Bottom));
        var center = CellCenter(prepared.Slot);
        center.Y = AtlasSize.Y - center.Y;
        var min = (lo - center) / pose.Scale - pose.Pivot;
        var max = (hi - center) / pose.Scale - pose.Pivot;
        var a = pose.Foot + snap + _right * min.X + _up * min.Y;
        var x = _right * (max.X - min.X);
        var y = _up * (max.Y - min.Y);

        // Vertex alpha carries an unclipped ramp. Clamping after interpolation keeps the
        // feet at ground level and the top of a drum at its full height.
        var ramp = ReceiverRamp(caster, pose, cell, min.Y, max.Y);
        var bottom = ReceiverVertex(prepared.Slot, pose.PhysicalHeight, ramp.X);
        var top = bottom.WithAlpha(ramp.Y);
        var origin = caster.Origin;
        vertices[0] = new DrawVertexUV2DColor(a, lo, bottom) { UV2 = origin };
        vertices[1] = new DrawVertexUV2DColor(a + x, new Vector2(hi.X, lo.Y), bottom) { UV2 = origin };
        vertices[2] = new DrawVertexUV2DColor(a + x + y, hi, top) { UV2 = origin };
        vertices[3] = vertices[2];
        vertices[4] = new DrawVertexUV2DColor(a + y, new Vector2(lo.X, hi.Y), top) { UV2 = origin };
        vertices[5] = vertices[0];
    }

    private Vector2 ReceiverRamp(in Caster caster, in Pose pose, AtlasCell cell, float bottom, float top)
    {
        if (!pose.Flat)
            return new Vector2(bottom, top) / pose.Height;

        // Prone actors, small items and tabletops are seen from above. A
        // standing object's front rises to its lid, then stays level.
        if (caster.Actor || caster.Item && !pose.Solid || _entities.HasComponent<PlaceableSurfaceComponent>(caster.Uid))
            return Vector2.One;

        var round = cell.PartCount == 1 && cell.Parts[0].Round;
        return new Vector2(0f, round ? 1.33f : 1.15f);
    }

    // Match Clyde.SpriteSortItem. Screen Y increases downwards, so the Top
    // field of the screen-space AABB is the sprite's lower edge.
    private readonly record struct ReceiverOrder(int Index, int Depth, uint Order, float Bottom, EntityUid Uid, Vector2 Snap)
        : IComparable<ReceiverOrder>
    {
        public int CompareTo(ReceiverOrder other)
        {
            var cmp = Depth.CompareTo(other.Depth);
            if (cmp != 0)
                return cmp;
            cmp = Order.CompareTo(other.Order);
            if (cmp != 0)
                return cmp;
            cmp = Bottom.CompareTo(other.Bottom);
            return cmp != 0 ? cmp : Uid.CompareTo(other.Uid);
        }
    }
}
