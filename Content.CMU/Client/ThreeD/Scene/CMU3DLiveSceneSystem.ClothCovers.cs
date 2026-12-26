using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private void SettleClothCovers()
    {
        static bool Net(SheetContact e) =>
            e.ModelId?.StartsWith("CMU3DMapVisorsPensRMCHelmetGarbNetting", StringComparison.Ordinal) == true;
        static bool Stand(SheetContact e) => e.ModelId is "CMU3DRequisitionDesk" or "CMU3DRMCBedAlt";

        if (!_looseGear.Any(Net) || !_looseGear.Any(Stand))
            return;

        // Source order is the same as PlaceOrderedPiles. Use the final display
        // boxes here so that any prior wall and desk offsets are already applied.
        var gear = _looseGear.Where(e => Net(e) || Stand(e))
            .OrderBy(Net).ThenBy(e => FlowerSortOrder(e.Shape.Uid, e.Sprite)).ToArray();
        var ids = gear.Select(e => e.Shape.Uid).ToHashSet();
        var indices = new Dictionary<EntityUid, List<int>>();
        for (var i = 0; i < _boxes.Count; i++)
        {
            if (_boxes[i].Source is not { } uid || !ids.Contains(uid))
                continue;
            if (!indices.TryGetValue(uid, out var list))
                indices.Add(uid, list = []);
            list.Add(i);
        }

        for (var i = 0; i < gear.Length; i++)
        {
            var item = gear[i];
            if (!Net(item) || MathF.Abs(item.Shape.Yaw) > .00001f ||
                !indices.TryGetValue(item.Shape.Uid, out var cloth))
                continue;

            var hosts = gear.Take(i).Where(h => h.Parent == item.Parent &&
                Vector2.DistanceSquared(h.Shape.Position, item.Shape.Position) < 4 &&
                indices.ContainsKey(h.Shape.Uid)).ToArray();
            if (!hosts.Any(Stand) || hosts.Any(h => MathF.Abs(h.Shape.Yaw) > .00001f))
                continue;
            var supports = hosts.SelectMany(h => indices[h.Shape.Uid]).Select(k => _boxes[k]).ToArray();
            SettleNetting(_boxes, cloth, supports);
        }
    }

    internal static void SettleNetting(List<CMU3DSceneBox> boxes, List<int> cloth, CMU3DSceneBox[] supports)
    {
        static bool Overlaps(CMU3DSceneBox a, CMU3DSceneBox b) =>
            MathF.Abs(a.Center.X - b.Center.X) < a.HalfSize.X + b.HalfSize.X - .00001f &&
            MathF.Abs(a.Center.Y - b.Center.Y) < a.HalfSize.Y + b.HalfSize.Y - .00001f;

        // Preserve the original order of crossing threads, lowering the hem
        // onto its nearest backing and allowing the upper fold to sag with it.
        var settled = new List<(CMU3DSceneBox Box, float Fall)>();
        foreach (var i in cloth.OrderBy(k => boxes[k].Center.Z + boxes[k].HalfSize.Z))
        {
            var box = boxes[i];
            var bottom = box.Center.Z - box.HalfSize.Z;
            var rest = float.NegativeInfinity;
            foreach (var host in supports)
            {
                var top = host.Center.Z + host.HalfSize.Z;
                if (top >= bottom - .16f && top <= bottom + .00001f && Overlaps(box, host))
                    rest = MathF.Max(rest, top + .002f);
            }
            var drop = float.IsFinite(rest) ? MathF.Max(0, bottom - rest) : 0;
            var fall = .7f * drop;
            foreach (var (other, limit) in settled)
                if (Overlaps(box, other))
                    fall = MathF.Min(fall, limit);
            settled.Add((box, fall));
            boxes[i] = box with
            {
                Center = box.Center - Vector3.UnitZ * ((drop + fall) * .5f),
                HalfSize = box.HalfSize + Vector3.UnitZ * ((drop - fall) * .5f),
            };
        }
    }
}
