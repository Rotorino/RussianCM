using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Robust.Client.GameObjects;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Join the four rock border frames at a common pivot after model admission.</summary>
internal sealed class CMU3DRockJoints
{
    private readonly record struct Edge(EntityUid Uid, SpriteComponent Sprite, int Start, int Count);
    private readonly Dictionary<(EntityUid Parent, Vector2 Position), List<Edge>> _edges = new();

    public void Add(EntityUid uid, SpriteComponent sprite, TransformComponent transform, int start, int count)
    {
        var key = (transform.ParentUid, transform.LocalPosition);
        if (!_edges.TryGetValue(key, out var list))
            _edges[key] = list = new List<Edge>();
        list.Add(new Edge(uid, sprite, start, count));
    }

    public void Fit(List<CMU3DSceneBox> boxes)
    {
        foreach (var group in _edges.Values)
        {
            if (group.Count < 2)
                continue;
            // The four 32px frames have identical anchors and vertical sorting bounds.
            group.Sort((a, b) => (a.Sprite.DrawDepth, a.Sprite.RenderOrder, a.Uid)
                .CompareTo((b.Sprite.DrawDepth, b.Sprite.RenderOrder, b.Uid)));
            var cells = new Dictionary<(int X, int Y, float W, float H), List<int>>();
            foreach (var edge in group)
            {
                for (var i = edge.Start; i < edge.Start + edge.Count; i++)
                {
                    var box = boxes[i];
                    // Shared partitions are aligned to half pixels. Ignore roundoff from cardinal rotation.
                    var key = ((int) MathF.Round(box.Center.X * 512), (int) MathF.Round(box.Center.Y * 512),
                        box.HalfSize.X, box.HalfSize.Y);
                    if (!cells.TryGetValue(key, out var list))
                        cells[key] = list = new List<int>();
                    list.Add(i);
                }
            }

            foreach (var cell in cells.Values)
            {
                if (cell.Count < 2)
                    continue;
                var count = cell.Count(i => boxes[i].SurfaceIndex != 0);
                if (count == 0)
                    continue;
                var bottom = cell.Min(i => boxes[i].Center.Z - boxes[i].HalfSize.Z);
                var top = cell.Max(i => boxes[i].Center.Z + boxes[i].HalfSize.Z);
                var rise = (top - bottom) / count;
                var level = 0;
                foreach (var index in cell)
                {
                    var box = boxes[index];
                    var shadow = box.SurfaceIndex == 0;
                    if (shadow && level < count)
                        continue;
                    var center = shadow ? top + .0015f : bottom + (level++ + .5f) * rise;
                    boxes[index] = box with
                    {
                        Center = new Vector3(box.Center.X, box.Center.Y, center),
                        HalfSize = new Vector3(box.HalfSize.X, box.HalfSize.Y, shadow ? .0005f : rise / 2),
                    };
                }
            }
        }
    }
}
