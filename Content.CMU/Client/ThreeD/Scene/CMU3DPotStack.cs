using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>
/// Both marker spawners run before deletion. Fit their independently selected models into
/// one footprint in the live sprite order, keeping each entity independently selectable.
/// </summary>
internal sealed class CMU3DPotStack
{
    private readonly record struct Plant(EntityUid Uid, bool Cm, bool LastRow, uint Order);
    private readonly Dictionary<(EntityUid, Vector2, int), List<Plant>> _sites = new();

    // CMU14 - the upright plant models are grounded at the exclusive painted
    // bottom of each 32px frame. Both source families have a .3 tile offset.
    private static bool LastRow(bool cm, int n) =>
        cm ? n is 3 or 21 or 29 or 30 : n is 3 or 6 or 14 or 21 or 28;

    private static bool Numbered(string prototype, out bool cm, out int n)
    {
        cm = prototype.StartsWith("CMPottedPlant", StringComparison.Ordinal);
        var prefix = cm ? "CMPottedPlant" : "PottedPlant";
        n = -1;
        return prototype.StartsWith(prefix, StringComparison.Ordinal) &&
               int.TryParse(prototype.AsSpan(prefix.Length), out n) && n >= 0 &&
               (cm ? n <= 30 : n <= 26 && n is not (9 or 25));
    }

    public static float? SourceFoot(string prototype)
    {
        if (prototype == "PottedPlantBioluminscent")
            return .3f - 15f / 32f;
        if (prototype == "PottedPlant28")
            return .3f - .5f;
        return Numbered(prototype, out var cm, out var n)
            ? .3f - (LastRow(cm, n) ? 16f : 15f) / 32f : null;
    }

    public void Add(EntityUid parent, EntityUid uid, Vector2 position, string prototype, int depth, uint order)
    {
        if (!Numbered(prototype, out var cm, out var n))
            return;
        var key = (parent, position, depth);
        if (!_sites.TryGetValue(key, out var list))
            _sites[key] = list = new();
        list.Add(new(uid, cm, LastRow(cm, n), order));
    }

    public void Fit(List<CMU3DSceneBox> boxes)
    {
        if (!_sites.Values.Any(site => site.Count is 2 or 4))
            return;
        var byOwner = new Dictionary<EntityUid, List<int>>();
        foreach (var site in _sites.Values)
        {
            if (site.Count is not (2 or 4) || site.Count(p => p.Cm) * 2 != site.Count)
                continue;
            foreach (var plant in site)
                byOwner[plant.Uid] = new();
        }
        for (var i = 0; i < boxes.Count; i++)
        {
            if (boxes[i].Source is { } owner && byOwner.TryGetValue(owner, out var list))
                list.Add(i);
        }

        foreach (var (key, site) in _sites)
        {
            if (site.Any(p => !byOwner.TryGetValue(p.Uid, out var parts) || parts.Count == 0))
                continue;
            var ordered = site.OrderBy(p => p.Order).ThenBy(p => p.Uid).ToArray();
            var layers = ordered.Select(p => byOwner[p.Uid]).ToArray();
            if (layers.Any(parts => parts.Any(i => boxes[i].Yaw != 0 || boxes[i].Pitch != 0)))
                continue;
            var bottoms = layers.Select(parts => parts.Min(i => boxes[i].Center.Z - boxes[i].HalfSize.Z)).ToArray();
            var lastRow = ordered.Any(p => p.LastRow);
            var pitch = .44f / ordered.Length;
            for (var k = 0; k < layers.Length; k++)
            {
                var indices = layers[k];
                var lo = indices.Min(i => boxes[i].Center.Y - boxes[i].HalfSize.Y);
                var hi = indices.Max(i => boxes[i].Center.Y + boxes[i].HalfSize.Y);
                var scale = (pitch - .002f) / (hi - lo);
                var y = key.Item2.Y + .22f - (k + .5f) * pitch;
                var z = bottoms.Max() - bottoms[k] + (lastRow && !ordered[k].LastRow ? 1f / 32 : 0);
                foreach (var i in indices)
                {
                    var box = boxes[i];
                    // CMU14 - preserve each source row across the fitted depth shift.
                    var centerY = y + (box.Center.Y - (lo + hi) / 2) * scale;
                    boxes[i] = box with
                    {
                        Center = new Vector3(box.Center.X, centerY, box.Center.Z + z),
                        SpriteLightOffset = box.SpriteLightOffset + (box.Center.Y - centerY),
                        HalfSize = new Vector3(box.HalfSize.X, box.HalfSize.Y * scale, box.HalfSize.Z),
                    };
                }
            }
        }
    }
}
