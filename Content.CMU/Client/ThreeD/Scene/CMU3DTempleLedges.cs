using System;
using System.Collections.Generic;
using System.Numerics;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Seat the temple props on their carved ledges along the source view ray.</summary>
internal sealed class CMU3DTempleLedges
{
    private const string South = "CMU3DPlanetPlatformEngineerStone0";
    private const string North = "CMU3DPlanetPlatformEngineerStone1";
    private const string Vessel = "CMU3DPlanetTempleVessel1Pose0";
    private const string Small = "CMU3DPlanetTempleSmallRuinbanner1";
    private const string Torn = "CMU3DPlanetTempleOldRuinbanner2";
    private readonly HashSet<(EntityUid Grid, string Edge, Vector2 Local)> _supports = new();
    private readonly List<(EntityUid Grid, string Edge, Vector2 Local, float Rise, int Start, int Count)> _props = new();

    public static bool Applies(string model) => model is North or South or Vessel or Small or Torn;

    public void Add(EntityUid grid, Vector2 local, string model, int start, int count)
    {
        if (count == 0)
            return;
        if (model is North or South)
        {
            _supports.Add((grid, model, local));
            return;
        }

        // The vessel meets the cap. The banner stays meet the second band
        // and the torn hem rests on the lowest riser.
        var center = MathF.Floor(local.X) + .5f;
        if (MathF.Abs(local.X - center) > 2f / 32)
            return;
        switch (model)
        {
            case Vessel:
                _props.Add((grid, South, new Vector2(center, local.Y), .19f, start, count));
                break;
            case Small:
                _props.Add((grid, North, new Vector2(center, local.Y - 9f / 32), .16f, start, count));
                break;
            case Torn:
                _props.Add((grid, North, new Vector2(center, local.Y - .5f), .04f, start, count));
                break;
        }
    }

    public void Fit(List<CMU3DSceneBox> boxes)
    {
        foreach (var p in _props)
        {
            if (!_supports.Contains((p.Grid, p.Edge, p.Local)))
                continue;
            var shift = new Vector3(0, -p.Rise, p.Rise);
            for (var i = p.Start; i < p.Start + p.Count; i++)
                boxes[i] = boxes[i] with { Center = boxes[i].Center + shift };
        }
    }
}
