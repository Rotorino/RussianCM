using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Join plain bench and rail boxes to the painted Hybrisa planter edge after admission.</summary>
internal sealed class CMU3DPlanterContact
{
    private readonly record struct Entry(EntityUid Uid, Vector2 Pivot, bool Rail);
    private readonly List<Entry> _pots = new();
    private readonly List<Entry> _peers = new();

    private readonly List<(EntityUid Uid, Vector2 Pivot, string Model)> _garden = new();

    public void Add(EntityUid uid, string model, Vector2 pivot, float yaw)
    {
        if (model == "CMU3DConcretePlanter" && Math.Abs(yaw) < .00001f)
            _pots.Add(new(uid, pivot, false));
        else if ((model is "CMU3DTanBenchLeft" or "CMU3DTanBenchRight" or "CMU3DStrataHandrail") &&
                 Math.Abs(MathF.Cos(yaw)) < .00001f)
            _peers.Add(new(uid, pivot, model == "CMU3DStrataHandrail"));
        else if (model is "CMU3DPottedPlant10" or "CMU3DColonyGlazingSolarisReinforced" or
                 "CMU3DCurtainRMCCurtainRedClosed" or "CMU3DColonyCMFence" or "CMU3DRMCBushe1" or "CMU3DPlatformEdge")
            _garden.Add((uid, pivot, model));
    }

    // Runs from planter.png in source pixels. Zero end denotes the open space above/below the RSI.
    private static readonly (int Top,int Bottom,int L,int R,int L2,int R2)[] Runs =
    [
        (-9999,5,0,0,0,0), (5,6,3,8,23,28), (6,7,2,9,22,29), (7,8,1,10,21,30),
        (8,25,1,30,0,0), (25,26,2,29,0,0), (26,27,3,28,0,0), (27,30,4,27,0,0),
        (30,32,4,28,0,0), (32,42,4,27,0,0), (42,43,3,28,0,0), (43,44,2,29,0,0),
        (44,61,1,30,0,0), (61,62,1,9,22,30), (62,63,2,8,23,29), (63,64,3,7,24,28),
        (64,9999,0,0,0,0),
    ];

    private static void Split(CMU3DSceneBox box, Vector2 pivot, float floor, bool foreground,
        List<CMU3DSceneBox> output)
    {
        var lo = box.Center.Z - box.HalfSize.Z - floor;
        var hi = box.Center.Z + box.HalfSize.Z - floor;
        if (foreground && lo >= .36799f)
        {
            output.Add(box);
            return;
        }

        var x0 = box.Center.X - box.HalfSize.Y - pivot.X;
        var x1 = box.Center.X + box.HalfSize.Y - pivot.X;
        var y0 = box.Center.Y - box.HalfSize.X - pivot.Y;
        var y1 = box.Center.Y + box.HalfSize.X - pivot.Y;
        var start = output.Count;
        static float Mount(float z) => z >= .368f ? z : .305f + z * (.063f / .368f);
        foreach (var run in Runs)
        {
            var low = Math.Max(y0, (48 - run.Bottom) / 32f);
            var high = Math.Min(y1, (48 - run.Top) / 32f);
            if (high-low < .00001f)
                continue;
            var cursor = x0;
            void Piece(float left, float right, bool inside)
            {
                if (right-left < .00001f || inside && !foreground)
                    return;
                var bottom = inside ? Mount(lo) : lo;
                var top = inside ? Mount(hi) : hi;
                var source = box with
                {
                    Center = new Vector3(pivot.X + (left+right)/2, pivot.Y + (low+high)/2, floor + (bottom+top)/2),
                    HalfSize = new Vector3((high-low)/2, (right-left)/2, (top-bottom)/2)
                };
                for (var j=output.Count-1; j>=start; j--)
                {
                    var previous = output[j];
                    if (Math.Abs(previous.Center.X-source.Center.X) > .00001f ||
                        Math.Abs(previous.Center.Z-source.Center.Z) > .00001f ||
                        Math.Abs(previous.HalfSize.Y-source.HalfSize.Y) > .00001f ||
                        Math.Abs(previous.HalfSize.Z-source.HalfSize.Z) > .00001f ||
                        Math.Abs(previous.Center.Y-previous.HalfSize.X-pivot.Y-high) > .00001f)
                        continue;
                    output[j] = previous with
                    {
                        Center = previous.Center - new Vector3(0,source.HalfSize.X,0),
                        HalfSize = previous.HalfSize + new Vector3(source.HalfSize.X,0,0)
                    };
                    return;
                }
                output.Add(source);
            }
            void Span(int left, int right)
            {
                var a = Math.Max(x0,(left-16)/32f);
                var b = Math.Min(x1,(right-16)/32f);
                if (b <= a)
                    return;
                Piece(cursor,a,false);
                Piece(a,b,true);
                cursor = b;
            }
            Span(run.L,run.R);
            Span(run.L2,run.R2);
            Piece(cursor,x1,false);
        }
        // A fragment smaller than the half-size quantization step would reject the entire source.
        for (var i=start; i<output.Count; i++)
            output[i] = output[i] with
            {
                HalfSize = Vector3.Max(output[i].HalfSize, new Vector3(1f / CMU3DSceneEncoding.HalfSizeScale))
            };
    }

    // Some saved ornaments arrive as concrete planters in the live client. Keep
    // their painted surfaces and pivot, fitting each end to the actual solids.
    private void FitGarden(Entry pot, List<CMU3DSceneBox> parts, float floor,
        Dictionary<EntityUid,List<CMU3DSceneBox>> groups, Dictionary<EntityUid,List<CMU3DSceneBox>> changes)
    {
        const float gap = .002f;
        var front = parts.Min(b => b.Center.Y - b.HalfSize.Y);
        var back = parts.Max(b => b.Center.Y + b.HalfSize.Y);
        var top = parts.Max(b => b.Center.Z + b.HalfSize.Z);
        var low = front;
        var high = back;
        EntityUid? plant = null;
        foreach (var peer in _garden)
        {
            var delta = peer.Pivot - pot.Pivot;
            if (Math.Abs(delta.X) > .001f || !groups.TryGetValue(peer.Uid, out var boxes))
                continue;
            if (peer.Model == "CMU3DPottedPlant10")
            {
                if (Math.Abs(delta.Y) < .001f && Math.Abs(boxes.Min(b => b.Center.Z - b.AxisAlignedHalfSize.Z) - floor) < .001f)
                    plant = peer.Uid;
                continue;
            }
            var platform = peer.Model == "CMU3DPlatformEdge";
            if (Math.Abs(delta.Y - (platform ? 0 : 1)) > .001f)
                continue;
            foreach (var box in boxes)
            {
                var half = box.AxisAlignedHalfSize;
                if (box.Center.Z + half.Z <= floor || box.Center.Z - half.Z >= top ||
                    Math.Abs(box.Center.X - pot.Pivot.X) >= .469f + half.X)
                    continue;
                if (platform)
                    low = Math.Max(low, box.Center.Y + half.Y + gap);
                else
                    high = Math.Min(high, box.Center.Y - half.Y - gap);
            }
        }
        // The front apron meets the rim at source row 50. Scale each side
        // about this shared seam so no UV rectangle straddles the join.
        var pivot = pot.Pivot.Y - 2f / 32;
        if (low >= pivot || high <= pivot || (low == front && high == back && plant == null))
            return;
        if (low != front || high != back)
        {
            float FitY(float y) => pivot + (y - pivot) * (y < pivot
                ? (pivot - low) / (pivot - front) : (high - pivot) / (back - pivot));
            changes[pot.Uid] = parts.Select(b =>
            {
                var a = FitY(b.Center.Y - b.HalfSize.Y);
                var z = FitY(b.Center.Y + b.HalfSize.Y);
                return b with
                {
                    Center = new Vector3(b.Center.X, (a + z) / 2, b.Center.Z),
                    HalfSize = new Vector3(b.HalfSize.X, (z - a) / 2, b.HalfSize.Z)
                };
            }).ToList();
        }
        if (plant is {} uid)
        {
            // Find the highest contact under the pot itself. Raised foliage
            // farther along the trough need not touch the pot's footprint.
            var lift = 0f;
            var bed = changes.TryGetValue(pot.Uid, out var adjusted) ? adjusted : parts;
            foreach (var support in bed)
            foreach (var box in groups[uid])
            {
                var delta = box.Center - support.Center;
                var reach = box.AxisAlignedHalfSize + support.HalfSize;
                if (Math.Abs(delta.X) < reach.X && Math.Abs(delta.Y) < reach.Y)
                    lift = Math.Max(lift, reach.Z - delta.Z + gap);
            }
            if (lift > 0)
                changes[uid] = groups[uid].Select(b => b with
                {
                    Center = b.Center + Vector3.UnitZ * lift
                }).ToList();
        }
    }

    private readonly record struct Display(EntityUid Parent, EntityUid Uid, Vector2 Pivot, int Depth, bool Plant);
    private List<Display>? _displays;

    public void AddDisplay(EntityUid parent, EntityUid uid, Vector2 pivot, int depth, bool plant)
    {
        (_displays ??= new()).Add(new Display(parent, uid, pivot, depth, plant));
    }

    // A west-facing CRT and the decorative plant can share a floor pivot. In the live
    // client the plant retains its prototype offset and draws above the screen. Keep
    // the painted XZ profile and the same clearance as the saved pot's depth fit.
    private void FitDisplays(List<CMU3DSceneBox> boxes)
    {
        if (_displays is not { Count: >= 2 } displays)
            return;
        foreach (var plant in displays)
        {
            if (!plant.Plant)
                continue;
            foreach (var screen in displays)
            {
                if (screen.Plant || plant.Parent != screen.Parent || plant.Pivot != screen.Pivot ||
                    plant.Depth <= screen.Depth)
                    continue;
                var front = float.PositiveInfinity;
                var back = float.NegativeInfinity;
                var bottom = float.PositiveInfinity;
                var baseZ = float.PositiveInfinity;
                foreach (var box in boxes)
                {
                    if (box.Source == screen.Uid)
                    {
                        front = Math.Min(front, box.Center.Y - box.AxisAlignedHalfSize.Y);
                        baseZ = Math.Min(baseZ, box.Center.Z - box.AxisAlignedHalfSize.Z);
                    }
                    else if (box.Source == plant.Uid)
                    {
                        back = Math.Max(back, box.Center.Y + box.AxisAlignedHalfSize.Y);
                        bottom = Math.Min(bottom, box.Center.Z - box.AxisAlignedHalfSize.Z);
                    }
                }
                var shift = front - back - .00625f;
                if (shift >= -.00001f || Math.Abs(bottom - baseZ) > .001f)
                    continue;
                for (var i = 0; i < boxes.Count; i++)
                {
                    var box = boxes[i];
                    if (box.Source == plant.Uid)
                        boxes[i] = box with
                        {
                            Center = box.Center + Vector3.UnitY * shift,
                            SpriteLightOffset = box.SpriteLightOffset - shift
                        };
                }
            }
        }
    }

    private readonly record struct FlowerBed(EntityUid Id, EntityUid Parent, Vector2 Pivot, ushort Surface);
    private readonly List<FlowerBed> _beds = new();
    private readonly List<FlowerBed> _flowers = new();

    public void TrackFlowerBed(EntityUid uid, EntityUid parent, string model, Vector2 pivot, float yaw)
    {
        if (MathF.Abs(yaw) > .00001f)
            return;
        switch (model)
        {
            case "CMU3DPlanetRMCPlanterBox":
                _beds.Add(new(uid, parent, pivot, 0));
                break;
            case "CMU3DFlowersy1":
                _flowers.Add(new(uid, parent, pivot, 33611));
                break;
            case "CMU3DPlanetRMCFlowersy2":
                _flowers.Add(new(uid, parent, pivot, 33614));
                break;
        }
    }

    // Partition the groundcover by the actual lattice footprint. Preserve the
    // complete original group if its host or one extra draw slot is missing.
    private void FitFlowerBeds(List<CMU3DSceneBox> boxes, int limit)
    {
        if (_flowers.Count == 0 || _beds.Count == 0)
            return;

        foreach (var flower in _flowers)
        {
            if (boxes.Count >= limit)
                return;
            var pots = _beds.Where(b => b.Parent == flower.Parent &&
                Vector2.DistanceSquared(b.Pivot, flower.Pivot) < .00000001f).ToArray();
            if (pots.Length != 1)
                continue;
            var pot = pots[0];
            var soil = boxes.Where(b => b.Source == pot.Id).ToArray();
            var shadows = boxes.Where(b => b.Source == flower.Id && b.SurfaceIndex == flower.Surface).ToArray();
            if (soil.Length != 64 || shadows.Length != 1)
                continue;
            var shadow = shadows[0];
            var origin = shadow.Center.Z - .013f;
            var inset = soil.Min(b => b.Center.Z + b.HalfSize.Z) - origin;
            var rim = soil.Max(b => b.Center.Z + b.HalfSize.Z) - origin;
            if (MathF.Abs(inset - .05f) > .0001f || MathF.Abs(rim - .13f) > .0001f)
                continue;

            ushort slot = flower.Surface == 33611 ? (ushort) 54401 : (ushort) 54403;
            var end = boxes.Count;
            for (var i = 0; i < end; i++)
            {
                var piece = boxes[i];
                if (piece.Source != flower.Id)
                    continue;
                if (piece.SurfaceIndex == flower.Surface)
                {
                    boxes[i] = piece with { Center = piece.Center + Vector3.UnitZ * inset, SurfaceIndex = slot };
                    boxes.Add(piece with { Center = piece.Center + Vector3.UnitZ * rim, SurfaceIndex = (ushort) (slot + 1) });
                    continue;
                }
                var offset = new Vector2(piece.Center.X, piece.Center.Y) - flower.Pivot;
                var rise = MathF.Max(MathF.Abs(offset.X), MathF.Abs(offset.Y)) >= .375f ? rim : inset;
                boxes[i] = piece with { Center = piece.Center + Vector3.UnitZ * rise };
            }
        }
    }

    public void Fit(List<CMU3DSceneBox> boxes, int limit)
    {
        FitFlowerBeds(boxes, limit);
        FitDisplays(boxes);
        if (_pots.Count == 0 || (_peers.Count == 0 && _garden.Count == 0))
            return;
        var wanted = _pots.Concat(_peers).Select(e=>e.Uid).ToHashSet();
        wanted.UnionWith(_garden.Select(e => e.Uid));
        var groups = boxes.Where(b=>b.Source is {} uid && wanted.Contains(uid))
            .GroupBy(b=>b.Source!.Value).ToDictionary(g=>g.Key,g=>g.ToList());
        var changes = new Dictionary<EntityUid,List<CMU3DSceneBox>>();
        var count = boxes.Count;
        foreach (var pot in _pots)
        {
            if (!groups.TryGetValue(pot.Uid,out var baseParts) || baseParts.Count != 21 ||
                baseParts.Any(b=>b.SurfaceIndex is < 36660 or > 36680))
                continue;
            var floor = baseParts.Min(b=>b.Center.Z-b.HalfSize.Z);
            FitGarden(pot, baseParts, floor, groups, changes);
            foreach (var peer in _peers)
            {
                var delta = peer.Pivot-pot.Pivot;
                if (Math.Abs(delta.X)>.5f || Math.Min(Math.Abs(delta.Y),Math.Abs(delta.Y-1))>.09f ||
                    changes.ContainsKey(peer.Uid) || !groups.TryGetValue(peer.Uid,out var parts) ||
                    peer.Rail && (Math.Abs(delta.X)>.001f || MathF.Sin(parts[0].Yaw)<0) ||
                    Math.Abs(parts.Min(b=>b.Center.Z-b.HalfSize.Z)-floor)>.001f ||
                    parts.Any(b=>b.SurfaceIndex!=0 || b.Shape!=CMU3DPartShape.Box || b.Pitch!=0 ||
                        Math.Abs(MathF.Cos(b.Yaw))>.00001f))
                    continue;
                var foreground = !peer.Rail && delta.Y < 0;
                var result = new List<CMU3DSceneBox>();
                foreach (var box in parts)
                    Split(box, pot.Pivot, floor, foreground, result);
                if (result.Count == 0 || count+result.Count-parts.Count>limit)
                    continue;
                count += result.Count-parts.Count;
                changes.Add(peer.Uid,result);
                if (foreground)
                    changes[pot.Uid] = baseParts.Select(b=>b with
                    {
                        Center = new Vector3(b.Center.X,b.Center.Y,floor+(b.Center.Z-floor)*.4f),
                        HalfSize = new Vector3(b.HalfSize.X,b.HalfSize.Y,b.HalfSize.Z*.4f)
                    }).ToList();
            }
        }
        if (changes.Count == 0)
            return;
        var output = new List<CMU3DSceneBox>(count);
        var seen = new HashSet<EntityUid>();
        foreach (var box in boxes)
        {
            if (box.Source is not {} uid || !changes.TryGetValue(uid,out var replacement))
                output.Add(box);
            else if (seen.Add(uid))
                output.AddRange(replacement);
        }
        boxes.Clear();
        boxes.AddRange(output);
    }
}
