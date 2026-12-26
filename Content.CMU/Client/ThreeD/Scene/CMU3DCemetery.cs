using System;
using System.Collections.Generic;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Resolve overlapping live cemetery sprites along the source viewing axis.</summary>
internal sealed class CMU3DCemetery
{
    private readonly record struct Item(EntityUid Parent, EntityUid Uid, Vector2 Pivot, int Depth,
        uint Order, string Model, int Start, int Count);

    private readonly List<Item> _items = new();
    private HashSet<int>? _covered;

    // Other contact passes still use the original indices until the reverse removal pass.
    public bool CoveredBlade(int index) => _covered?.Contains(index) == true;

    public void Add(EntityUid parent, EntityUid uid, Vector2 pivot, Vector2 offset, int depth,
        uint order, string model, int start, int count)
    {
        if (count == 0 || (model != "CMU3DPlanetTorii" && offset != Vector2.Zero))
            return;
        _items.Add(new Item(parent, uid, pivot, depth, order, model, start, count));
    }

    public void Fit(List<CMU3DSceneBox> boxes)
    {
        // All three must be present on the same grid. A lone marker has no contact to resolve.
        foreach (var gate in _items)
        {
            if (gate.Model != "CMU3DPlanetTorii" || !Aligned(gate, boxes))
                continue;
            var cross = _items.Find(i => i.Model == "CMU3DPlanetRMCGraveCross" && SameTile(i, gate));
            var stone = _items.Find(i => i.Model == "CMU3DPlanetRMCGravestone1" && SameTile(i, gate));
            if (!Aligned(cross, boxes) || !Aligned(stone, boxes))
                continue;

            // Both unrotated 32px layers use the same pivot and Y sort. Clyde breaks ties by UID.
            var inFront = (cross.Depth, cross.Order, cross.Uid).CompareTo((stone.Depth, stone.Order, stone.Uid)) > 0;
            var a = Span(boxes, cross.Start, cross.Count);
            var b = Span(boxes, stone.Start, stone.Count);
            const float gap = .002f;
            var shift = inFront ? MathF.Min(0, b.Min.Y - a.Max.Y - gap) : MathF.Max(0, b.Max.Y - a.Min.Y + gap);
            Move(boxes, cross.Start, cross.Count, shift);

            var obstacles = new[] { gate, stone, cross };
            foreach (var grass in _items)
            {
                var delta = grass.Pivot - gate.Pivot;
                if (grass.Model != "CMU3DRMCGrassa1" || grass.Parent != gate.Parent || delta.Y != 0 ||
                    MathF.Abs(delta.X) > 1 || !Aligned(grass, boxes))
                    continue;
                for (var i = grass.Start; i < grass.Start + grass.Count; i++)
                {
                    var blade = boxes[i];
                    if (blade.Source != grass.Uid || blade.SurfaceIndex != 0 || blade.Yaw != 0 ||
                        blade.Shape is not (CMU3DPartShape.WedgeY or CMU3DPartShape.WedgeYReverse))
                        continue;

                    // Retain the painted ground layer. Only shorten raised blades where
                    // the solid marker or gate occupies their original footprint.
                    var min = blade.Center - blade.HalfSize;
                    var max = blade.Center + blade.HalfSize;
                    foreach (var obstacle in obstacles)
                    {
                        for (var k = obstacle.Start; k < obstacle.Start + obstacle.Count; k++)
                        {
                            var solid = boxes[k];
                            if (solid.SurfaceIndex != 0 || solid.Shape != CMU3DPartShape.Box || solid.Yaw != 0)
                                continue;
                            var low = solid.Center - solid.HalfSize;
                            var high = solid.Center + solid.HalfSize;
                            if (high.X <= min.X || low.X >= max.X || high.Y <= min.Y || low.Y >= max.Y ||
                                high.Z <= min.Z || low.Z >= max.Z)
                                continue;
                            if (low.Z > min.Z + gap)
                                max.Z = low.Z - gap;
                            else if (low.Y - min.Y > max.Y - high.Y)
                                max.Y = low.Y - gap;
                            else
                                min.Y = high.Y + gap;
                        }
                    }

                    if (max.Y - min.Y <= gap || max.Z - min.Z <= gap)
                        (_covered ??= new()).Add(i);
                    else
                        boxes[i] = blade with { Center = (min + max) / 2, HalfSize = (max - min) / 2 };
                }
            }
        }
    }

    private static bool SameTile(Item a, Item b) => a.Parent == b.Parent && a.Pivot == b.Pivot;

    private static bool Aligned(Item item, List<CMU3DSceneBox> boxes) =>
        item.Count > 0 && boxes[item.Start].Yaw == 0 && boxes[item.Start].Source == item.Uid;

    private static (Vector3 Min, Vector3 Max) Span(List<CMU3DSceneBox> boxes, int start, int count)
    {
        var min = new Vector3(float.PositiveInfinity);
        var max = new Vector3(float.NegativeInfinity);
        for (var i = start; i < start + count; i++)
        {
            var box = boxes[i];
            min = Vector3.Min(min, box.Center - box.HalfSize);
            max = Vector3.Max(max, box.Center + box.HalfSize);
        }
        return (min, max);
    }

    private static void Move(List<CMU3DSceneBox> boxes, int start, int count, float distance)
    {
        if (distance == 0)
            return;
        for (var i = start; i < start + count; i++)
            boxes[i] = boxes[i] with { Center = boxes[i].Center + new Vector3(0, distance, 0) };
    }
}
