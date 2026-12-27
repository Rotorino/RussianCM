using System.Linq;
using System.Numerics;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    // One inventory object depicts three disconnected fragments. Keep the
    // draw order resolved by PlaceOrderedPiles, then lower unsupported pieces.
    private void SettleFragments()
    {
        const string prefix = "CMU3DMapHunterBoneChips";
        if (!_boneDisplays.Any(site => site.ModelId?.StartsWith(prefix, StringComparison.Ordinal) == true))
            return;
        var sites = _boneDisplays.ToDictionary(site => site.Shape.Uid);
        var indices = new Dictionary<EntityUid, List<int>>();
        for (var i = 0; i < _boxes.Count; i++)
        {
            if (_boxes[i].Source is not {} id || !sites.ContainsKey(id))
                continue;
            if (!indices.TryGetValue(id, out var list))
                indices[id] = list = [];
            list.Add(i);
        }
        var fragments = indices.Keys.Where(id =>
            sites[id].ModelId?.StartsWith(prefix, StringComparison.Ordinal) == true);
        foreach (var uid in fragments.OrderBy(id => HatRect.From(_boxes[indices[id][0]], Vector2.Zero).Low.Z))
        {
            var site = sites[uid];
            var origin = site.Shape.Position;
            var supports = new List<HatRect>();
            foreach (var (id, boxes) in indices)
            {
                var peer = sites[id];
                if (id == uid || site.Parent != peer.Parent ||
                    MathF.Abs(MathF.Sin(2 * peer.Shape.Yaw)) > .00001f ||
                    Vector2.Abs(origin - peer.Shape.Position) is { X: > 2 } or { Y: > 2 })
                    continue;
                foreach (var j in boxes)
                    supports.Add(HatRect.From(_boxes[j], origin));
            }
            foreach (var i in indices[uid])
            {
                var box = _boxes[i];
                var bounds = HatRect.From(box, origin);
                if (bounds.Low.Z <= 0)
                    continue;
                var top = 0f;
                foreach (var peer in supports)
                {
                    if (peer.High.Z > top && peer.High.Z <= bounds.Low.Z + .00001f &&
                        MathF.Min(bounds.High.X, peer.High.X) - MathF.Max(bounds.Low.X, peer.Low.X) > .0001f &&
                        MathF.Min(bounds.High.Y, peer.High.Y) - MathF.Max(bounds.Low.Y, peer.Low.Y) > .0001f)
                        top = peer.High.Z;
                }
                var shift = MathF.Min(0, (top > 0 ? top + .002f : 0) - bounds.Low.Z);
                _boxes[i] = box with { Center = box.Center + new Vector3(0, 0, shift) };
            }
        }
    }
}
