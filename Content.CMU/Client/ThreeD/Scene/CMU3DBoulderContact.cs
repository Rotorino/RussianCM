using System;
using System.Collections.Generic;
using System.Numerics;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Fit the live mineral depth to its immediate neighbors without moving its painted XZ face.</summary>
internal sealed class CMU3DBoulderContact
{
    private readonly record struct Item(EntityUid Parent, EntityUid Uid, Vector2 Pivot, int Depth, uint Order,
        string Model, int Start, int Count);

    private readonly List<Item> _rocks = new();
    private readonly List<Item> _peers = new();

    public const string Broad = "CMU3DPlanetRMCBoulderLarge";
    public const string Wide = "CMU3DPlanetRMCBoulderWide";
    public const string Large = "CMU3DPlanetRMCBoulderLarge1";
    public const string Crate = "CMU3DLargeWoodCrate";
    public const string Tree = "CMU3DPlanetRMCTreeJoshua";
    public const string Wall = "CMU3DPlanetTerrainCave";

    public void Add(EntityUid parent, EntityUid uid, Vector2 pivot, int depth, uint order,
        string model, int start, int count)
    {
        if (count == 0)
            return;
        var item = new Item(parent, uid, pivot, depth, order, model, start, count);
        if (model is Wide or Large or Broad)
            _rocks.Add(item);
        else if (model is Crate or Tree or Wall || TallGrass(model))
            _peers.Add(item);
    }

    public static bool TallGrass(string model) =>
        model.StartsWith("CMU3DPlanetTallGrassDesert", StringComparison.Ordinal);

    private const float Gap = 4f / CMU3DSceneEncoding.CoordinateScale;

    // The live grass is made of upright wedges. Keep the blades at their original X and Z,
    // using only the depth left behind each rock strip within this patch's own grid tile.
    private static void FitBlades(List<CMU3DSceneBox> boxes, Item rock, Item grass)
    {
        var north = grass.Pivot.Y + .5f;
        for (var j = grass.Start; j < grass.Start + grass.Count; j++)
        {
            var blade = boxes[j];
            if (blade.Source != grass.Uid || blade.Yaw != 0 || blade.Pitch != 0)
                continue;
            var south = grass.Pivot.Y - .5f;
            for (var i = rock.Start; i < rock.Start + rock.Count; i++)
            {
                var part = boxes[i];
                var distance = Vector3.Abs(part.Center - blade.Center) - part.HalfSize - blade.HalfSize;
                if (distance.X >= 0 || distance.Z >= 0)
                    continue;
                south = Math.Max(south, part.Center.Y + part.HalfSize.Y + Gap);
            }
            // Same-row desert grass draws below the rock. A blade can be fully in front
            // after the southern edge retreats, even when their boxes no longer intersect.
            if (south <= blade.Center.Y - blade.HalfSize.Y + .00001f || north - south < .1f)
                continue;
            var center = blade.Center;
            var half = blade.HalfSize;
            center.Y = north - (north - center.Y) * (north - south);
            half.Y *= north - south;
            boxes[j] = blade with { Center = center, HalfSize = half };
        }
    }

    public void Fit(List<CMU3DSceneBox> boxes)
    {
        foreach (var rock in _rocks)
        {
            var low = float.MaxValue;
            var high = float.MinValue;
            var valid = true;
            for (var i = rock.Start; i < rock.Start + rock.Count; i++)
            {
                var part = boxes[i];
                valid &= part.Source == rock.Uid && part.Yaw == 0 && part.Pitch == 0;
                low = Math.Min(low, part.Center.Y - part.HalfSize.Y);
                high = Math.Max(high, part.Center.Y + part.HalfSize.Y);
            }
            if (!valid || high <= low)
                continue;

            var min = rock.Pivot.Y - .5f + Gap;
            var max = rock.Pivot.Y + .5f - Gap;
            var touching = false;
            foreach (var peer in _peers)
            {
                if (peer.Parent != rock.Parent)
                    continue;
                var delta = peer.Pivot - rock.Pivot;
                var sameRow = Math.Abs(delta.Y) < .001f && Math.Abs(Math.Abs(delta.X) - 1) < .001f;
                var southBoundary = (rock.Model == Large && peer.Model == Wall ||
                    rock.Model == Broad && TallGrass(peer.Model)) &&
                    Math.Abs(delta.Y + 1) < .001f && Math.Abs(delta.X) < 1.001f;
                if (!southBoundary && !(rock.Model == Wide && sameRow && peer.Model is Crate or Tree))
                    continue;

                // A southern obstacle only cuts into the front. Keep the original rear edge.
                if (southBoundary)
                    max = Math.Min(max, high);

                // The two 32px-high sprites share a baseline. Clyde breaks their depth and order
                // ties by live entity ID. Joshua foliage draws above the mineral at Overdoors.
                var behind = southBoundary || (peer.Depth, peer.Order, peer.Uid)
                    .CompareTo((rock.Depth, rock.Order, rock.Uid)) > 0;
                for (var j = peer.Start; j < peer.Start + peer.Count; j++)
                {
                    var b = boxes[j];
                    if (b.Source != peer.Uid)
                        continue;
                    var h = b.AxisAlignedHalfSize;
                    for (var i = rock.Start; i < rock.Start + rock.Count; i++)
                    {
                        var a = boxes[i];
                        var distance = Vector3.Abs(a.Center - b.Center) - a.HalfSize - h;
                        if (distance.X >= 0 || distance.Z >= 0)
                            continue;
                        touching |= distance.Y < 0;
                        if (behind)
                            min = Math.Max(min, b.Center.Y + h.Y + Gap);
                        else
                            max = Math.Min(max, b.Center.Y - h.Y - Gap);
                    }
                }
            }
            if (touching && max - min >= .1f)
            {
                var scale = Math.Min(1, (max - min) / (high - low));
                var bottom = Math.Clamp(low, min, Math.Max(min, max - scale * (high - low)));
                for (var i = rock.Start; i < rock.Start + rock.Count; i++)
                {
                    var part = boxes[i];
                    var center = part.Center;
                    var half = part.HalfSize;
                    center.Y = bottom + (center.Y - low) * scale;
                    half.Y *= scale;
                    boxes[i] = part with { Center = center, HalfSize = half };
                }
            }
            if (rock.Model is Wide or Broad)
            {
                foreach (var peer in _peers)
                {
                    var delta = peer.Pivot - rock.Pivot;
                    if (peer.Parent == rock.Parent && TallGrass(peer.Model) &&
                        Math.Abs(delta.Y) < .001f && Math.Abs(Math.Abs(delta.X) - 1) < .001f)
                        FitBlades(boxes, rock, peer);
                }
            }
        }
    }
}
