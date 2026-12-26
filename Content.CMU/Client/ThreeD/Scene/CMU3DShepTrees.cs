using System;
using System.Numerics;
using Robust.Shared.GameObjects;
using Robust.Client.GameObjects;
using Robust.Shared.Maths;
using System.Collections.Generic;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Resolve the jointly selected trunk and crown. Only the crown follows RMCSpriteFade.</summary>
internal static class CMU3DShepTrees
{
    public const string Prototype = "CMUShepTreeLarge";
    private const string Rsi = "CMU14/Objects/Decoration/Flora/shep_tresslarge.rsi";
    private static readonly Dictionary<(string, string), Dictionary<string, (string State, Color? Color)>> Pairs = Build();

    private static Dictionary<(string, string), Dictionary<string, (string State, Color? Color)>> Build()
    {
        var result = new Dictionary<(string, string), Dictionary<string, (string State, Color? Color)>>();
        for (var i = 1; i <= 8; i++)
        {
            var body = $"trunk0{i}";
            result[(body, "foliage00")] = new() { ["body"] = (body, null) };
            foreach (var color in "gyo")
            {
                var crown = $"foliage0{i}{color}";
                result[(body, crown)] = new() { ["foliage"] = (crown, null) };
            }
        }
        return result;
    }

    public static CMU3DSceneMatch? Resolve(CMU3DSceneCatalog catalog, string prototype,
        IReadOnlyDictionary<string, (string State, Color? Color)> selected)
    {
        if (prototype != Prototype)
            return catalog.ResolveRandomSprite(prototype, selected);
        if (selected.Count != 2 || !selected.TryGetValue("body", out var body) ||
            !selected.TryGetValue("foliage", out var crown) ||
            (body.Color ?? Color.White) != Color.White || (crown.Color ?? Color.White) != Color.White ||
            !Pairs.TryGetValue((body.State, crown.State), out var key))
            return null;
        var match = catalog.ResolveRandomSprite(prototype, key);
        return match?.Model.ReferenceRsi == Rsi ? match : null;
    }

    public static bool TryAlpha(SpriteComponent sprite,
        IReadOnlyDictionary<string, (string State, Color? Color)> selected, out float alpha)
    {
        alpha = 1;
        var index = 0;
        foreach (var layer in sprite.AllLayers)
        {
            if (index > 1 || !layer.Visible || layer.Color.WithAlpha(1f) != Color.White ||
                !CMU3DSourceReference.Matches(layer.ActualRsi?.Path.ToString(), Rsi) ||
                !selected.TryGetValue(index == 0 ? "body" : "foliage", out var part) ||
                layer.RsiState.Name != part.State || index == 0 && layer.Color.A != 1)
                return false;
            if (index++ == 1)
                alpha = layer.Color.A;
        }
        return index == 2;
    }

    public static void Fade(List<CMU3DSceneBox> boxes, float alpha)
    {
        // Work on this frame's copy, leaving geometry cache entries intact.
        for (var i = boxes.Count - 1; i >= 0; i--)
        {
            var box = boxes[i];
            if (box.SurfaceIndex is < 25187 or > 25849)
                continue;
            if (alpha <= 0)
                boxes.RemoveAt(i);
            else
                boxes[i] = box with { Color = box.Color.WithAlpha(box.Color.A * alpha) };
        }
    }

    // The stock draw-order tie for a shared row is the live client UID.
    public static void FitRows(List<CMU3DSceneBox> boxes, Dictionary<EntityUid, Vector2> roots)
    {
        var rows = new Dictionary<int, List<(EntityUid Uid, int Start, int End, float X)>>();
        for (var i = 0; i < boxes.Count; i++)
        {
            var first = boxes[i];
            if (first.Source is not { } uid || !roots.TryGetValue(uid, out var pivot) || first.Yaw != 0)
                continue;
            var start = i;
            while (i + 1 < boxes.Count && boxes[i + 1].Source == uid)
                i++;
            var row = (int) MathF.Round(pivot.Y * 1024);
            if (!rows.TryGetValue(row, out var list))
                rows[row] = list = new();
            list.Add((uid, start, i, pivot.X));
        }
        foreach (var list in rows.Values)
        {
            if (list.Count < 2)
                continue;
            list.Sort((a,b) => a.Uid.CompareTo(b.Uid));
            var rank = new int[list.Count];
            var shared = new bool[list.Count];
            var bands = 1;
            for (var i = 0; i < list.Count; i++)
            {
                for (var j = 0; j < i; j++)
                {
                    if (MathF.Abs(list[i].X - list[j].X) >= 4)
                        continue;
                    shared[i] = shared[j] = true;
                    rank[i] = Math.Max(rank[i], rank[j]+1);
                }
                bands = Math.Max(bands, rank[i]+1);
            }
            for (var i = 0; i < list.Count; i++)
            {
                if (!shared[i])
                    continue;
                var item = list[i];
                var origin = roots[item.Uid].Y;
                for (var j = item.Start; j <= item.End; j++)
                {
                    var p = boxes[j];
                    var front = p.Center.Y - origin - p.HalfSize.Y;
                    var back = p.Center.Y - origin + p.HalfSize.Y;
                    front = -(.085f + .40f * (rank[i] + .06f - 1.4f * front) / bands);
                    if (back < 0)
                        back = -.07f;
                    // CMU14 - fitting shared rows changes depth, not the sprite light position.
                    var centerY = origin + (front + back)/2;
                    boxes[j] = p with
                    {
                        Center = new Vector3(p.Center.X, centerY, p.Center.Z),
                        SpriteLightOffset = p.SpriteLightOffset + (p.Center.Y - centerY),
                        HalfSize = new Vector3(p.HalfSize.X, (back-front)/2, p.HalfSize.Z)
                    };
                }
            }
        }
    }
}
