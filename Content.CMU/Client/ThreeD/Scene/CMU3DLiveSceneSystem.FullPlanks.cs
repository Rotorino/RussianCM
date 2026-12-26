using System.Linq;
using System.Numerics;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool _hasFullPlanks;

    private void SeatFullPlanks()
    {
        var racks = _hatSites.Where(kv => kv.Value.Exact && kv.Value.Model == "CMU3DStorageRack").ToArray();
        if (racks.Length == 0)
            return;
        foreach (var (uid, site) in _hatSites)
        {
            if (!site.Exact || site.Model != "CMU3DMapPlankSingles" ||
                MetaData(uid).EntityPrototype?.ID != "RMCPlankWood50")
                continue;
            var parts = _boxes.Where(box => box.Source == uid).ToArray();
            if (parts.Length != 8 || parts.Any(box => MathF.Abs(box.Yaw) > .00001f))
                continue;
            var bottom = parts.Min(box => box.Center.Z - box.HalfSize.Z);
            foreach (var (id, rack) in racks)
            {
                if (Transform(id).ParentUid != Transform(uid).ParentUid ||
                    Vector2.DistanceSquared(site.Pivot, rack.Pivot) > .02f)
                    continue;
                var shelf = _boxes.Where(box => box.Source == id).ToArray();
                if (shelf.Length == 0 || shelf.Any(box => MathF.Abs(box.Yaw) > .00001f))
                    continue;

                var top = shelf.FirstOrDefault(box => MathF.Abs(box.Center.Z + box.HalfSize.Z - bottom + .002f) < .00001f
                    && box.HalfSize.X > .39f && box.HalfSize.Y > .27f);
                if (top.HalfSize == Vector3.Zero)
                    continue;
                var x = (parts.Min(box => box.Center.X - box.HalfSize.X) +
                         parts.Max(box => box.Center.X + box.HalfSize.X)) / 2 - top.Center.X;
                // Match the open rack's front posts at -.252 with .001 clearance.
                var shift = top.Center.Y - .251f - parts.Min(box => box.Center.Y - box.HalfSize.Y);
                if (MathF.Abs(x) >= .025f || shift <= 0 || shift >= 1f / 32)
                    continue;
                for (var i = 0; i < _boxes.Count; i++)
                {
                    if (_boxes[i].Source == uid)
                        _boxes[i] = _boxes[i] with { Center = _boxes[i].Center + new Vector3(0, shift, 0) };
                }
                break;
            }
        }
    }
}
