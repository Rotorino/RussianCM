using System.Numerics;
using System.Linq;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Maths;
using Robust.Shared.Prototypes;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly List<(EntityUid Uid, Vector2 Position, float Yaw, IReadOnlyList<CMU3DModelPart> Parts)> _groundRemainsHosts = [];
    private static readonly ProtoId<CMU3DModelPrototype> HatchetContactPose = "CMU3DPlanetHatchetOnRemains";

    private CMU3DSceneMatch HatchetOnParasite(EntityUid uid, CMU3DSceneMatch original, SpriteComponent hatchet)
    {
        if (_catalog?.Resolve("RMCParasiteProp") is not { Exact: true } parasite)
            return original;
        var xform = Transform(uid);
        var yaw = (float)_transform.GetWorldRotation(uid).Theta;
        var origin = _transform.GetWorldPosition(xform) -
            CMU3DSpriteAppearance.RotateOffset(new Vector2(.096807f, -.127454f), yaw);
        var margin = new Vector2(.01f);
        _wallTargets.Clear();
        _lookup.GetEntitiesIntersecting(xform.MapID, new Box2(origin-margin,origin+margin), _wallTargets, LookupFlags.Uncontained);
        EntityUid? host = null;
        foreach (var (other,sprite) in _wallTargets)
        {
            if (MetaData(other).EntityPrototype?.ID != "RMCParasiteProp" || Transform(other).ParentUid != xform.ParentUid ||
                !sprite.Visible || sprite.Color.A <= 0 || sprite.Scale != Vector2.One || sprite.Offset != Vector2.Zero ||
                Vector2.DistanceSquared(origin,_transform.GetWorldPosition(other)) > .00002f*.00002f ||
                MathF.Abs(MathF.IEEERemainder((float)_transform.GetWorldRotation(other).Theta-yaw,MathF.Tau)) > .00001f ||
                FlowerSortOrder(other,sprite).CompareTo(FlowerSortOrder(uid,hatchet)) >= 0)
                continue;
            var layers = sprite.AllLayers.Where(l => l.Visible).ToArray();
            if (layers.Length == 1 && layers[0].Color.A > 0 && layers[0].RsiState.IsValid && layers[0].RsiState.Name == "impregnated" &&
                CMU3DSourceReference.Matches(layers[0].ActualRsi?.Path.ToString(), parasite.Model.ReferenceRsi))
            {
                host = other;
                break;
            }
        }
        if (host is {} target && ParasiteAtMetalWall(target,parasite,Comp<SpriteComponent>(target)).Model.ID ==
                "CMU3DPlanetRMCParasitePropMetalWallFoot" &&
            _prototypes.TryIndex(HatchetContactPose,out var pose))
            return original with { Model = pose };
        return original;
    }

    private CMU3DSceneMatch ParasiteAtMetalWall(EntityUid uid, CMU3DSceneMatch original, SpriteComponent parasite)
    {
        var xform = Transform(uid);
        var yaw = (float)_transform.GetWorldRotation(uid).Theta;
        var wallOrigin = _transform.GetWorldPosition(xform) -
            CMU3DSpriteAppearance.RotateOffset(new Vector2(.67651f, .26151f), yaw);
        var margin = new Vector2(.01f);
        _wallTargets.Clear();
        _lookup.GetEntitiesIntersecting(xform.MapID, new Box2(wallOrigin-margin,wallOrigin+margin), _wallTargets, LookupFlags.Uncontained);
        foreach (var (other, sprite) in _wallTargets)
        {
            if (MetaData(other).EntityPrototype?.ID != "CMWallMetal" || Transform(other).ParentUid != xform.ParentUid ||
                !sprite.Visible || sprite.Scale != Vector2.One || sprite.Offset != Vector2.Zero ||
                Vector2.DistanceSquared(wallOrigin,_transform.GetWorldPosition(other)) > .00002f*.00002f ||
                MathF.Abs(MathF.IEEERemainder((float)_transform.GetWorldRotation(other).Theta-yaw,MathF.Tau)) > .00001f ||
                FlowerSortOrder(other,sprite).CompareTo(FlowerSortOrder(uid,parasite)) >= 0)
                continue;
            var corners = sprite.AllLayers.Where(l => l.Visible).ToArray();
            if (corners.Length == 4 && corners.All(l => l.RsiState.IsValid && l.RsiState.Name == "metal0" &&
                    CMU3DSourceReference.Matches(l.ActualRsi?.Path.ToString(), "_RMC14/Structures/Walls/metal.rsi")) &&
                _prototypes.TryIndex<CMU3DModelPrototype>(original.Model.ID+"MetalWallFoot",out var wrapped))
                return original with { Model = wrapped };
        }
        return original;
    }

    private CMU3DSceneMatch AshOnStoneLip(EntityUid uid, CMU3DSceneMatch original)
    {
        var xform = Transform(uid);
        var origin = _transform.GetWorldPosition(xform);
        var margin = new Vector2(.51f);
        if (!TryComp(uid, out SpriteComponent? ash))
            return original;
        _wallTargets.Clear();
        _lookup.GetEntitiesIntersecting(xform.MapID, new Box2(origin-margin,origin+margin), _wallTargets, LookupFlags.Uncontained);
        foreach (var (other, sprite) in _wallTargets)
        {
            if (!sprite.Visible || sprite.Offset != Vector2.Zero || sprite.Scale != Vector2.One ||
                MetaData(other).EntityPrototype?.ID != "RMCPlatformHybrisaStone" ||
                Transform(other).ParentUid != xform.ParentUid || Transform(other).LocalPosition != xform.LocalPosition ||
                FlowerSortOrder(uid, ash).CompareTo(FlowerSortOrder(other, sprite)) <= 0 ||
                !sprite.AllLayers.Any(l => l.Visible && l.RsiState.IsValid && l.RsiState.Name == "stone" &&
                    CMU3DSourceReference.Matches(l.ActualRsi?.Path.ToString(), "_RMC14/Structures/platforms.rsi")))
                continue;
            var delta = (float)(_transform.GetWorldRotation(other) - _transform.GetWorldRotation(uid)).Theta;
            if (MathF.Abs(MathF.IEEERemainder(delta+MathF.PI/2,MathF.Tau)) < .00001f &&
                _prototypes.TryIndex<CMU3DModelPrototype>(original.Model.ID+"WestStoneLip",out var perched))
                return original with { Model = perched };
        }
        return original;
    }

    internal float PuddlePlaneHeight(EntityUid uid, SpriteComponent sprite)
    {
        const float floor = .01f;
        if (!TryComp(uid, out MetaDataComponent? meta) ||
            meta.EntityPrototype?.ID is not ("PuddleSmear" or "PuddleBlood" or "PuddleVomit"))
            return floor;

        var xform = Transform(uid);
        foreach (var host in _groundRemainsHosts)
        {
            if (!TryComp(host.Uid, out MetaDataComponent? source) || source.EntityPrototype?.ID != "CMCatwalkShiva" ||
                !TryComp(host.Uid, out TransformComponent? support) || support.ParentUid != xform.ParentUid ||
                Vector2.DistanceSquared(support.LocalPosition, xform.LocalPosition) > .000001f ||
                !TryComp(host.Uid, out SpriteComponent? grate) ||
                FlowerSortOrder(host.Uid, grate).CompareTo(FlowerSortOrder(uid, sprite)) >= 0)
                continue;
            return host.Parts.Max(part => part.Max.Z) + .002f;
        }
        return floor;
    }

    private void PlaceGroundRemains()
    {
        foreach (var item in _surfaceProps)
        {
            if (!item.Exact || item.Model.ID is not ("CMU3DPlanetAsh" or "CMU3DPlanetRMCParasiteProp") ||
                !_surfaceOffsets.TryGetValue(item.Uid, out var offset) || !TryComp(item.Uid, out SpriteComponent? sprite))
                continue;
            var parent = Transform(item.Uid).ParentUid;
            foreach (var host in _groundRemainsHosts)
            {
                var delta = item.Position + new Vector2(offset.X, offset.Y) - host.Position;
                if (delta.LengthSquared() > .25f || Transform(host.Uid).ParentUid != parent ||
                    !TryComp(host.Uid, out SpriteComponent? hostSprite) ||
                    FlowerSortOrder(host.Uid, hostSprite).CompareTo(FlowerSortOrder(item.Uid, sprite)) >= 0)
                    continue;
                var origin = CMU3DSpriteAppearance.RotateOffset(delta, -host.Yaw);
                foreach (var part in item.Model.Parts)
                {
                    if (MathF.Abs(part.Min.Z) > .00001f)
                        continue;
                    // Each bottom column is one source pixel wide.
                    var count = Math.Max(1, (int)MathF.Round((part.Max.Y - part.Min.Y) * 32));
                    var x = (part.Min.X + part.Max.X) / 2;
                    for (var row = 0; row < count; row++)
                    {
                        var y = part.Min.Y + (row + .5f) * (part.Max.Y - part.Min.Y) / count;
                        var point = origin + CMU3DSpriteAppearance.RotateOffset(new Vector2(x, y), item.Yaw - host.Yaw);
                        foreach (var face in host.Parts)
                        {
                            if (point.X >= face.Min.X && point.X <= face.Max.X &&
                                point.Y >= face.Min.Y && point.Y <= face.Max.Y)
                                offset.Z = Math.Max(offset.Z, face.Max.Z + .002f);
                        }
                    }
                }
            }
            _surfaceOffsets[item.Uid] = offset;
        }
    }
}
