using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private const string GuardianModel = "CMU3DMapShowcaseRobot";
    private const string RunedWallModel = "CMU3DSandstoneTempleRunedStructuralWall";
    private const string EbonyMaskModel = "CMU3DMapClanWearCMUYautjaMaskPred01Ebony";
    private readonly List<SheetContact> _clanPieces = [];

    private readonly record struct ClanMount(Vector2 Origin, bool Guardian, float Depth)
    {
        public CMU3DSceneBox Upright(CMU3DSceneBox box)
        {
            var local = new Vector2(box.Center.X, box.Center.Y) - Origin;
            var scale = Guardian ? .75f : 1f;
            var center = Guardian ? .5f : 1.5f;
            var direction = Guardian ? 1f : -1f;
            return box with
            {
                Center = new Vector3(Origin.X + local.X * scale,
                    Origin.Y + direction * (Depth + box.Center.Z * .5f), center + local.Y),
                HalfSize = new Vector3(box.HalfSize.X * scale, box.HalfSize.Z * .5f, box.HalfSize.Y),
                SurfaceAxis = CMU3DSurfaceAxis.XZ,
            };
        }
    }

    internal void PlaceClanPieces(Dictionary<EntityUid, Vector3> offsets, List<CMU3DSceneBox> boxes)
    {
        var mounts = new Dictionary<EntityUid, ClanMount>();
        foreach (var group in _clanPieces.Where(p => MathF.Abs(p.Shape.Yaw) < .0001f)
                     .GroupBy(p => (p.Parent, p.Shape.Position)))
        {
            if (group.Any(p => p.ModelId == "CMU3DMapStationRack"))
            {
                // Move the cloth one source pixel clear of both raised wire loops.
                foreach (var cape in group.Where(p => p.ModelId == "CMU3DMapClanWearCMUYautjaCapePoncho"))
                {
                    offsets.TryGetValue(cape.Shape.Uid, out var old);
                    offsets[cape.Shape.Uid] = old + new Vector3(1f/32,0,0);
                    var pos = cape.Shape.Position + Vector2.UnitX/32;
                    var index = _clanPieces.IndexOf(cape);
                    _clanPieces[index] = cape with { Shape = cape.Shape with { Position = pos } };
                }
            }

            var hosts = group.Where(p => p.ModelId is GuardianModel or RunedWallModel).ToArray();
            if (hosts.Length != 1)
                continue;
            var host = hosts[0];
            var guardian = host.ModelId == GuardianModel;
            var gear = group.Where(p => p.ModelId == EbonyMaskModel ||
                    guardian && p.ModelId is ("CMU3DMapClanWearCMUYautjaClanGreaves2" or "CMU3DMapClanWearCMUYautjaHeavyClanArmor"))
                .OrderBy(p => FlowerSortOrder(p.Shape.Uid, p.Sprite)).ToList();
            if (gear.Count == 0)
                continue;
            // The guardian covers Items in stock draw order. Start with
            // the nearest layer and work back. Wall masks face outward.
            if (guardian)
                gear.Reverse();
            var backing = host.Shape.Parts.Select(p => (p.Min, p.Max)).ToList();
            var scale = guardian ? .75f : 1f;
            var center = guardian ? .5f : 1.5f;
            foreach (var item in gear)
            {
                var edge = float.NegativeInfinity;
                foreach (var part in item.Shape.Parts)
                foreach (var (low,high) in backing)
                {
                    var x = MathF.Min(part.Max.X*scale, high.X) - MathF.Max(part.Min.X*scale, low.X);
                    var z = MathF.Min(part.Max.Y+center, high.Z) - MathF.Max(part.Min.Y+center, low.Z);
                    if (x > .00001f && z > .00001f)
                        edge = MathF.Max(edge, guardian ? high.Y : -low.Y);
                }
                if (!float.IsFinite(edge))
                    continue;
                var mount = new ClanMount(item.Shape.Position, guardian, edge + .002f);
                mounts[item.Shape.Uid] = mount;
                offsets.TryGetValue(host.Shape.Uid, out var offset);
                offsets[item.Shape.Uid] = offset;
                foreach (var part in item.Shape.Parts)
                {
                    var a = mount.Depth + part.Min.Z*.5f;
                    var b = mount.Depth + part.Max.Z*.5f;
                    backing.Add((new Vector3(part.Min.X*scale, guardian ? a : -b, part.Min.Y+center),
                        new Vector3(part.Max.X*scale, guardian ? b : -a, part.Max.Y+center)));
                }
            }
        }
        var loose = _clanPieces.Where(p => p.ModelId == "CMU3DMapStationRack" ||
            p.Primary && !mounts.ContainsKey(p.Shape.Uid)).ToList();
        PlaceOrderedPiles(loose, offsets, false, supportsFirst: true);
        if (mounts.Count == 0)
            return;
        for (var i = 0; i < boxes.Count; i++)
        {
            var box = boxes[i];
            if (box.Source is {} uid && mounts.TryGetValue(uid, out var mount))
                boxes[i] = mount.Upright(box);
        }
    }
}
