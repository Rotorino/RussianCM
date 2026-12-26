using System;
using System.Collections.Generic;
using System.Numerics;
using Robust.Shared.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Clear a discarded wrapper at the front edge without moving either source pivot.</summary>
internal sealed class CMU3DDisposalContact
{
    private readonly HashSet<(EntityUid Grid, Vector2 Position)> _film = new();
    private readonly List<(EntityUid Grid, Vector2 Local, Vector2 Center, int Start, int Count)> _chutes = new();

    public void Add(EntityUid grid, Vector2 local, Vector2 center, string model, int start, int count)
    {
        if (count == 0)
            return;
        if (model == "CMU3DPlanetTrashBurritoWrapper")
            _film.Add((grid, local));
        else if (model == "CMU3DDisposalUnit")
            _chutes.Add((grid, local, center, start, count));
    }

    public void Fit(List<CMU3DSceneBox> boxes)
    {
        // At a 17 px separation the 8 px flap reaches -9/32 in chute coordinates.
        // Retain the rear half and scale the inferred forward depth by 7/8.
        foreach (var chute in _chutes)
        {
            if (!_film.Contains((chute.Grid, chute.Local - new Vector2(0, 17f / 32))))
                continue;
            for (var i = chute.Start; i < chute.Start + chute.Count; i++)
            {
                var box = boxes[i];
                var y = box.Center.Y - chute.Center.Y;
                var low = Edge(y - box.HalfSize.Y);
                var high = Edge(y + box.HalfSize.Y);
                boxes[i] = box with
                {
                    Center = new Vector3(box.Center.X, chute.Center.Y + (low + high) / 2, box.Center.Z),
                    HalfSize = new Vector3(box.HalfSize.X, (high - low) / 2, box.HalfSize.Z)
                };
            }
        }
    }

    private static float Edge(float y) => y < 0 ? y * .875f : y;
}
