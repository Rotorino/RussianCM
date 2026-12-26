using System;
using System.Collections.Generic;
using System.Numerics;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Keep grass blades and mushroom stalks rooted while resolving overlapping floor-object silhouettes.</summary>
internal static class CMU3DCharonGrass
{
    private readonly record struct Entry(int Start, EntityUid Source, Vector2 Point, float Floor, bool Planter);

    public static void Fit(List<CMU3DSceneBox> boxes)
    {
        List<Entry>? items = null;
        for (var i = 0; i + 3 < boxes.Count; i++)
        {
            var foot = boxes[i];
            if (foot.Source is { } planter && foot.SurfaceIndex == 26320 && foot.Yaw == 0 &&
                i + 14 < boxes.Count && boxes[i + 14].Source == planter &&
                boxes[i + 14].SurfaceIndex is 26330 or 26336)
            {
                (items ??= new()).Add(new Entry(i, planter, new Vector2(foot.Center.X, foot.Center.Y - .4375f),
                    foot.Center.Z - foot.HalfSize.Z, true));
                i += 14;
                continue;
            }
            if (foot.Source is not { } uid || foot.SurfaceIndex is < 26040 or > 26199 ||
                (foot.SurfaceIndex - 26040) % 4 != 0 || foot.Yaw != 0 ||
                boxes[i + 3].Source != uid || boxes[i + 3].SurfaceIndex != foot.SurfaceIndex + 3)
                continue;
            (items ??= new()).Add(new Entry(i, uid, new Vector2(foot.Center.X, foot.Center.Y),
                foot.Center.Z + foot.HalfSize.Z - .014f, false));
            i += 3;
        }
        if (items == null)
            return;
        items.Sort((a, b) =>
        {
            var dy = b.Point.Y.CompareTo(a.Point.Y);
            return dy != 0 ? dy : a.Source.CompareTo(b.Source);
        });
        var rank = new int[items.Count];
        var after = new int[items.Count];
        var roots = new int[items.Count];
        for (var i = 0; i < roots.Length; i++)
            roots[i] = i;
        int Root(int i)
        {
            while (roots[i] != i)
            {
                roots[i] = roots[roots[i]];
                i = roots[i];
            }
            return i;
        }
        var edges = new List<(int Prior, int Next)>();
        for (var i = 1; i < items.Count; i++)
        {
            var item = items[i];
            for (var j = i - 1; j >= 0; j--)
            {
                var prior = items[j];
                if (prior.Point.Y - item.Point.Y >= .99999f)
                    break;
                if (MathF.Abs(prior.Point.X - item.Point.X) >= .99999f ||
                    MathF.Abs(prior.Floor - item.Floor) > .00001f)
                    continue;
                rank[i] = Math.Max(rank[i], rank[j] + 1);
                edges.Add((j, i));
                roots[Root(i)] = Root(j);
            }
        }
        var beds = new bool[items.Count];
        for (var i = 0; i < items.Count; i++)
            if (items[i].Planter)
                beds[Root(i)] = true;
        for (var k = edges.Count - 1; k >= 0; k--)
        {
            var (j, i) = edges[k];
            after[j] = Math.Max(after[j], after[i] + 1);
        }
        for (var i = 0; i < items.Count; i++)
        {
            var count = rank[i] + after[i] + 1;
            if (count == 1)
                continue;
            var item = items[i];
            var bed = beds[Root(i)];
            for (var j = item.Start; j < item.Start + (item.Planter ? 15 : 4); j++)
            {
                var p = boxes[j];
                var shadow = (!item.Planter && j == item.Start && (p.SurfaceIndex is < 26080 or >= 26132)) ||
                             p.SurfaceIndex == 26177;
                var tip = shadow ? 0 : p.Center.Z + p.HalfSize.Z - item.Floor;
                var top = bed ? .135f + (.16f * rank[i] + .5f * tip) / count :
                    .014f + (.26f * rank[i] + .9f * tip) / count;
                var low = shadow ? top - .002f : item.Planter ? 0 : .01f;
                boxes[j] = p with
                {
                    Center = new Vector3(p.Center.X, p.Center.Y, item.Floor + (top + low) / 2),
                    HalfSize = new Vector3(p.HalfSize.X, p.HalfSize.Y, (top - low) / 2)
                };
            }
        }
        ClearLavaPanels(boxes, items);
    }

    // Run after the border joints and the floor-object layers have both been fitted.
    private static void ClearLavaPanels(List<CMU3DSceneBox> boxes, List<Entry> items)
    {
        for (var i = 0; i < boxes.Count; i++)
        {
            var panel = boxes[i];
            if (panel.SurfaceIndex is < 26400 or > 26685 || MathF.Abs(MathF.IEEERemainder(panel.Yaw, MathF.Tau)) > .00001f)
                continue;
            var bottom = panel.Center.Z - panel.HalfSize.Z;
            var top = panel.Center.Z + panel.HalfSize.Z;
            var crown = float.NegativeInfinity;
            var floor = 0f;
            // Items are already sorted north to south. Skip rows outside this panel.
            var reach = panel.HalfSize.Y + .49999f;
            var first = 0;
            var end = items.Count;
            while (first < end)
            {
                var mid = (first + end) / 2;
                if (items[mid].Point.Y - panel.Center.Y >= reach)
                    first = mid + 1;
                else
                    end = mid;
            }
            for (var index = first; index < items.Count; index++)
            {
                var item = items[index];
                if (panel.Center.Y - item.Point.Y >= reach)
                    break;
                if (item.Planter || bottom < item.Floor - .00001f || top > item.Floor + .21f ||
                    MathF.Abs(item.Point.X - panel.Center.X) >= panel.HalfSize.X + .49999f)
                    continue;
                floor = item.Floor;
                for (var j = item.Start; j < item.Start + 4; j++)
                    crown = MathF.Max(crown, boxes[j].Center.Z + boxes[j].HalfSize.Z);
            }
            if (!float.IsFinite(crown))
                continue;
            // Use the same monotone function across a joint. Keep solid feet on the floor.
            float Raised(float z) => MathF.Max(z, crown + .006f + .5f * (z - floor - .014f));
            var low = bottom > floor + .00001f ? Raised(bottom) : bottom;
            var high = Raised(top);
            boxes[i] = panel with
            {
                Center = new Vector3(panel.Center.X, panel.Center.Y, (low + high) / 2),
                HalfSize = new Vector3(panel.HalfSize.X, panel.HalfSize.Y, (high - low) / 2),
            };
        }
    }
}
