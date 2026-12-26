using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Map;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly record struct DisplayContact(EntityUid Uid, string Model, EntityCoordinates Anchor,
        List<RoofRect> Parts, float Elevation, int DrawDepth, uint Order);
    private readonly List<DisplayContact> _targetContacts = [];
    private readonly List<DisplayContact> _targetSupports = [];

    private static bool IsDisplayTarget(string? prototype) => prototype is "RMCTargetHuman" or "RMCTargetArmored"
        or "RMCTargetClown" or "RMCTargetSyndicate" or "RMCTargetXeno" or "TargetStrange"
        or "CMUHunterShipPlacedRMCTargetHumanTargetHSouth";

    internal void ClearDisplayContacts()
    {
        _targetContacts.Clear();
        _targetSupports.Clear();
    }

    internal void CollectDisplayContact(EntityUid uid, string? prototype, SpriteComponent sprite,
        CMU3DModelPrototype model, Vector2 position, float yaw, IReadOnlyList<CMU3DModelPart> parts, EntityUid map)
    {
        var target = IsDisplayTarget(prototype);
        if (!target && prototype is not ("RMCCrateBase" or "RMCCarpetBlue2" or "ConveyorBelt"
            or "CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile5East"
            or "CMUHunterShipPlacedCMUYautjaStructureHunterFloorsHunterTile6East"))
            return;
        var elevation = _elevation.PhysicalHeight(uid, _elevation.Depth(map), true);
        var rectangles = new List<RoofRect>();
        var c = MathF.Cos(yaw);
        var s = MathF.Sin(yaw);
        foreach (var part in parts)
        {
            if (part.Shape != CMU3DPartShape.Box || part.Pitch != 0 ||
                target && (part.Label != "Cutout backing" || part.Min.Z != 0))
                continue;
            var mid = (part.Min + part.Max) * .5f;
            var extent = (part.Max - part.Min) * .5f;
            var angle = yaw + part.YawRadians;
            rectangles.Add(new RoofRect(position + new Vector2(mid.X*c-mid.Y*s, mid.X*s+mid.Y*c),
                new Vector2(MathF.Cos(angle), MathF.Sin(angle)), new Vector2(extent.X, extent.Y), elevation+part.Max.Z));
        }
        (target ? _targetContacts : _targetSupports).Add(new DisplayContact(uid, model.ID,
            Transform(uid).Coordinates, rectangles, elevation, sprite.DrawDepth, sprite.RenderOrder));
    }

    internal void PlaceDisplayTargets(Dictionary<EntityUid, Vector3> offsets)
    {
        foreach (var group in _targetContacts.GroupBy(row => (row.Anchor,row.Model)))
        {
            var ordered = group.OrderBy(t => t.DrawDepth).ThenBy(t => t.Order).ThenBy(t => t.Uid.Id).ToArray();
            for (var i=0; i<ordered.Length; i++)
            {
                var target = ordered[i];
                var offset = offsets.GetValueOrDefault(target.Uid);
                offset.Y += ((ordered.Length-1)*.5f-i)*.05f;
                foreach (var host in _targetSupports)
                {
                    if (host.Anchor != target.Anchor || host.DrawDepth > target.DrawDepth ||
                        host.DrawDepth == target.DrawDepth && (host.Order > target.Order ||
                        host.Order == target.Order && host.Uid.Id > target.Uid.Id))
                        continue;
                    var shift = offsets.GetValueOrDefault(host.Uid);
                    foreach (var part in host.Parts)
                    {
                        var top = part.Top + shift.Z - target.Elevation;
                        if (top <= offset.Z)
                            continue;
                        var rect = part with {Center = part.Center + new Vector2(shift.X,shift.Y)};
                        foreach (var foot in target.Parts)
                        {
                            if (!rect.Intersects(foot with {Center = foot.Center + new Vector2(offset.X,offset.Y)}))
                                continue;
                            offset.Z = top;
                            break;
                        }
                    }
                }
                offsets[target.Uid] = offset;
            }
        }
    }
}
