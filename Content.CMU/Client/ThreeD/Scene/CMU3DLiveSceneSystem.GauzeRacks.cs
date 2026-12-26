using System.Collections.Generic;
using System.Linq;
using System.Numerics;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private const string GauzePacket = "CMU3DMapDressingAU14HemostaticGauzePacket";
    private const string GauzeBand = "CMU3DAU14TourniquetInsigniaExtraCloud";

    private readonly record struct GauzeSlot(string Model, float X, float Y, float Left, float North, int Below);

    // Matches gauze_racks.py. The upper surface of the shelf lies below
    // its raised lip. Each packet adds .053 plus .002 of clearance.
    private static readonly GauzeSlot[][] GauzeRacks =
    [
        [
            new(GauzePacket, -.166183f, .108771f, -.07f, .04f, -1),
            new(GauzePacket, .146317f, .087938f, .03f, .01f, 0),
            new(GauzePacket, -.08285f, -.099562f, -.04f, -.02f, 1),
        ],
        [
            new(GauzePacket, -.23078f, .1774f, -.19f, -.003f, -1),
            new(GauzePacket, .1606f, .16924f, .22f, -.004f, -1),
            new(GauzeBand, -.181854f, -.18137f, -.253f, .012f, 0),
            new(GauzeBand, .17691f, -.18137f, .253f, -.038f, 1),
        ],
        [new(GauzePacket, .092083f, .082689f, -.134f, .17f, -1)],
    ];

    private void SettleGauzePackets(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var rack in _dressings)
        {
            if (rack.ModelId != "CMU3DStorageRack" || Math.Abs(rack.Shape.Yaw) >= .0001f)
                continue;
            var nearby = _dressings.Where(e => e.ModelId == GauzePacket && e.Parent == rack.Parent &&
                Vector2.DistanceSquared(e.Shape.Position, rack.Shape.Position) < .25f).ToArray();
            if (nearby.Length == 0)
                continue;
            offsets.TryGetValue(rack.Shape.Uid, out var basis);
            foreach (var group in GauzeRacks)
            {
                var heights = new float[group.Length];
                for (var i = 0; i < group.Length; i++)
                {
                    var slot = group[i];
                    var height = slot.Below < 0 ? .948f : heights[slot.Below];
                    heights[i] = height;
                    if (slot.Model == GauzeBand && height <= .948f)
                        continue;
                    IEnumerable<SheetContact> candidates = slot.Model == GauzeBand ? _dressingEdges : nearby;
                    foreach (var item in candidates)
                    {
                        var delta = item.Shape.Position - rack.Shape.Position;
                        if (item.Parent != rack.Parent || item.ModelId != slot.Model ||
                            Math.Abs(item.Shape.Yaw) >= .0001f ||
                            Vector2.Distance(delta, new Vector2(slot.X, slot.Y)) >= .0001f)
                            continue;
                        offsets[item.Shape.Uid] = basis + new Vector3(slot.Left - delta.X, slot.North - delta.Y, height + .002f);
                        heights[i] += .055f;
                        break;
                    }
                }
            }
        }
    }
}
