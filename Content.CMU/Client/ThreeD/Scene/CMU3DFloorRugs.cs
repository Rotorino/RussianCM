using Content.Shared.CMU14.ThreeD;
using System.Linq;
using System.Numerics;
using Robust.Client.GameObjects;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Resolve the two grey mat layers from the current sprite order and painted footprints.</summary>
internal sealed class CMU3DFloorRugs
{
    private readonly List<((int, uint, float, EntityUid) Order, Vector2 Min, Vector2 Max)> _mats = [];
    private readonly HashSet<EntityUid> _upper = [];

    public void Clear()
    {
        _strips.Clear();
        _mats.Clear();
        _upper.Clear();
    }

    public void Add(EntityUid uid, SpriteComponent sprite, Vector2 position, float yaw)
    {
        // South/east paint a 23 by 47 strip. North/west paint a 47 by 23 strip.
        var turn = (int)MathF.Floor(yaw / (MathF.PI / 2) + .5f) & 3;
        var min = position + new Vector2(-1, turn < 2 ? -1 : 9 / 32f);
        var max = position + (turn < 2 ? new Vector2(-9, 15) / 32 : new Vector2(15 / 32f, 1));
        var order = CMU3DOutdoorAppearance.StainDrawOrder(sprite.DrawDepth, sprite.RenderOrder,
            position.Y, sprite.Offset.Y - 1, uid);
        _mats.Add((order, min, max));
    }

    public void Rank()
    {
        _mats.Sort((a, b) => a.Order.CompareTo(b.Order));
        for (var i = 1; i < _mats.Count; i++)
        {
            var mat = _mats[i];
            for (var j = 0; j < i; j++)
            {
                var other = _mats[j];
                if (mat.Min.X >= other.Max.X || mat.Max.X <= other.Min.X ||
                    mat.Min.Y >= other.Max.Y || mat.Max.Y <= other.Min.Y)
                    continue;
                _upper.Add(mat.Order.Item4);
                break;
            }
        }
    }

    public string? Replacement(EntityUid uid, string model, SpriteComponent sprite)
    {
        if (model == "CMU3DPlanetFloorRugGreySouth" && _upper.Contains(uid))
            return "CMU3DPlanetFloorRugGreyUpperSouth";
        if (model == "CMU3DPlanetFloorRugRedSouth" && sprite.Offset == new Vector2(.5f, .5f) &&
            sprite.BaseRSI?.Path.ToString().EndsWith("/CMU14/HunterShip/obj/structures/props/ice_colony/Tiger_Rugs.rsi",
                StringComparison.Ordinal) == true && sprite.AllLayers.Any(l => l.Visible && l.RsiState.Name == "Bengal"))
            return "CMU3DPlanetFloorRugBengalSouth";
        return null;
    }

    private readonly List<(Vector2 Center, Vector2 Size, float Top)> _strips = [];

    public void Collect(CMU3DModelPrototype model, Vector2 position)
    {
        if (model.SupportSurfaces.Length == 0 || !model.ID.StartsWith("CMU3DPlanetFloorRug", StringComparison.Ordinal))
            return;
        foreach (var part in model.Parts)
        {
            var size = part.Max - part.Min;
            var center = (part.Min + part.Max) * .5f;
            _strips.Add((position + new Vector2(center.X, center.Y), new Vector2(size.X, size.Y), part.Max.Z));
        }
    }

    // Edge contacts miss the center-point support test. Keep objects already on furniture in place.
    public float Contact(CMU3DModelPrototype model, Vector2 position, float yaw, float height)
    {
        if (_strips.Count == 0 || height >= .022f || model.Placement != "surface")
            return height;
        var c = MathF.Cos(yaw);
        var s = MathF.Sin(yaw);
        var absCos = MathF.Abs(c);
        var absSin = MathF.Abs(s);
        var bottom = float.PositiveInfinity;
        foreach (var strip in _strips)
        {
            var delta = position - strip.Center;
            if (MathF.Abs(delta.X) > 2.5f || MathF.Abs(delta.Y) > 2.5f)
                continue;
            if (float.IsPositiveInfinity(bottom))
            {
                foreach (var part in model.Parts)
                {
                    part.Bounds(out var min, out _);
                    bottom = MathF.Min(bottom, min.Z);
                }
            }
            var lift = strip.Top - bottom + .002f;
            if (lift <= height)
                continue;
            foreach (var part in model.Parts)
            {
                part.Bounds(out var lo, out var hi);
                if (lo.Z + height > strip.Top + 1e-6f)
                    continue;
                var dx = 2 * delta.X + c * (lo.X + hi.X) - s * (lo.Y + hi.Y);
                var dy = 2 * delta.Y + s * (lo.X + hi.X) + c * (lo.Y + hi.Y);
                var w = hi.X - lo.X;
                var h = hi.Y - lo.Y;
                if (MathF.Abs(dx) < strip.Size.X + absCos * w + absSin * h - 1e-6f &&
                    MathF.Abs(dy) < strip.Size.Y + absCos * h + absSin * w - 1e-6f &&
                    MathF.Abs(dx * c + dy * s) < w + absCos * strip.Size.X + absSin * strip.Size.Y - 1e-6f &&
                    MathF.Abs(-dx * s + dy * c) < h + absCos * strip.Size.Y + absSin * strip.Size.X - 1e-6f)
                {
                    height = lift;
                    break;
                }
            }
        }
        return height;
    }
}
