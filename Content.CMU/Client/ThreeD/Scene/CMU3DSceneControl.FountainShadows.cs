using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Client.Graphics;
using Robust.Shared.Prototypes;
using SixLabors.ImageSharp.PixelFormats;

namespace Content.Client.CMU14.ThreeD.Scene;

internal readonly record struct CMU3DSourcePlane(EntityUid Source, Vector3 Offset, Vector2 Size, ushort Surface,
    CMU3DOutdoorSprite Kind, float Yaw = 0);

public sealed partial class CMU3DLiveSceneSystem
{
    private readonly List<CMU3DSourcePlane> _fountainShadows = [];
    private readonly List<CMU3DSourcePlane> _landingSignDetails = [];

    private CMU3DSceneMatch MountedLandingSign(EntityUid uid, CMU3DSceneMatch original)
    {
        var xform = Transform(uid);
        var yaw = (float)_transform.GetWorldRotation(uid).Theta;
        var origin = _transform.GetWorldPosition(xform);
        var center = origin + CMU3DSpriteAppearance.RotateOffset(new Vector2(0,-1),yaw);
        var margin = new Vector2(1.25f);
        string? mount = null;
        var left = false;
        var right = false;
        _wallTargets.Clear();
        _lookup.GetEntitiesIntersecting(xform.MapID, new Box2(center-margin,center+margin), _wallTargets, LookupFlags.Uncontained);
        foreach (var (other,sprite) in _wallTargets)
        {
            var host = MetaData(other).EntityPrototype?.ID;
            if (!sprite.Visible || host is not ("CMTableReinforced" or "CMPlatform") ||
                Transform(other).ParentUid != xform.ParentUid)
                continue;
            var relative = CMU3DSpriteAppearance.RotateOffset(_transform.GetWorldPosition(other)-origin,-yaw);
            if (host=="CMTableReinforced" && Vector2.Distance(relative,new Vector2(0,-1))<.01f)
            {
                mount = "Counter";
                break;
            }
            if (host!="CMPlatform" || MathF.Cos((float)_transform.GetWorldRotation(other).Theta-yaw)>=-.99999f)
                continue;
            var seat = original.Model.GroundOffset.Y+8/32f-.39f-relative.Y;
            if (seat is > .37f and < .46f)
            {
                left |= MathF.Abs(relative.X+15.5f/32)<.46f;
                right |= MathF.Abs(relative.X-15f/32)<.46f;
            }
        }
        if (left && right)
            mount ??= "Platform";
        if (mount != null && _prototypes.TryIndex<CMU3DModelPrototype>(original.Model.ID+mount,out var mounted))
            return original with { Model = mounted };
        return original;
    }

    private static bool HasLandingSignDetails(CMU3DModelPrototype model, IReadOnlyList<CMU3DModelPart> parts) =>
        model.ReferenceRsi == "_RMC14/Structures/landing_signs.rsi" && parts.Count > 0 &&
        parts[^1] is { Label: "Translucent source details", Surface: not null, SurfaceAxis: CMU3DSurfaceAxis.XZ };

    private void CollectLandingSignDetails(EntityUid uid, CMU3DModelPrototype model, IReadOnlyList<CMU3DModelPart> parts,
        Vector2 anchorOffset, float yaw)
    {
        if (!HasLandingSignDetails(model,parts) || parts[^1].Surface is not { } surface || !_prototypes.TryIndex(surface,out var artwork))
            return;
        var part = parts[^1];
        var center = (part.Min + part.Max)/2;
        var xy = anchorOffset + CMU3DSpriteAppearance.RotateOffset(new Vector2(center.X,part.Min.Y),yaw);
        _landingSignDetails.Add(new(uid,new Vector3(xy,center.Z),new Vector2(part.Max.X-part.Min.X,part.Max.Z-part.Min.Z),
            artwork.AtlasIndex,CMU3DOutdoorSprite.LandingSignDetail,yaw));
    }

    private void CollectFountainShadow(EntityUid uid, CMU3DModelPrototype model, IReadOnlyList<CMU3DModelPart>? frame)
    {
        if (!model.ID.StartsWith("CMU3DPlanetFountain",StringComparison.Ordinal) || frame is not { Count: >0 } ||
            frame[^1] is not { Label: "Fountain shadow", Surface: { } surface } shadow ||
            !_prototypes.TryIndex(surface,out var artwork))
            return;
        var center = (shadow.Min+shadow.Max)/2;
        var offset = new Vector3(model.GroundOffset+new Vector2(center.X,center.Y),shadow.Max.Z);
        var size = new Vector2(shadow.Max.X-shadow.Min.X,shadow.Max.Y-shadow.Min.Y);
        _fountainShadows.Add(new(uid,offset,size,artwork.AtlasIndex,CMU3DOutdoorSprite.FountainShadow));
    }
}

public sealed partial class CMU3DSceneControl
{
    private readonly List<CMU3DSourcePlane> _sourcePlanes = [];
    private readonly Dictionary<ushort, OwnedTexture> _planeTextures = [];

    // These few billboard details need normal sRGB sampling, unlike the raw scene atlas.
    // Reuse the source pixels even when no individual PNG exists in the client package.
    private Texture PlaneTexture(ushort index)
    {
        if (_planeTextures.TryGetValue(index, out var texture))
            return texture;

        var (width, height, pixels) = SurfaceLibrary.ImageData(index);
        var size = new Vector2i(width, height);
        texture = _clyde.CreateBlankTexture<Rgba32>(size, "cmu-3d-plane");
        _planeTextures.Add(index, texture);
        texture.SetSubImage(Vector2i.Zero, size, pixels);
        return texture;
    }

    internal void SetSourcePlanes(List<CMU3DSourcePlane> shadows,List<CMU3DSourcePlane> details)
    {
        _sourcePlanes.Clear();
        _sourcePlanes.AddRange(shadows);
        _sourcePlanes.AddRange(details);
    }

    private void CollectSourcePlanes(SharedTransformSystem transforms, CMU3DElevationSystem elevation, CMU3DCameraFrame camera)
    {
        foreach (var shadow in _sourcePlanes)
        {
            if (_billboardCandidates.Count>=AtlasSlots)
                break;
            if (!_entities.TryGetComponent(shadow.Source,out TransformComponent? xform) || !SceneMaps.Contains(xform.MapID) ||
                !_entities.TryGetComponent(shadow.Source,out SpriteComponent? sprite) || !CMU3DOutdoorAppearance.SpriteVisible(sprite) ||
                !_entities.TryGetComponent(shadow.Source,out MetaDataComponent? meta) ||
                (meta.Flags & (MetaDataFlags.Detached|MetaDataFlags.InContainer))!=0)
                continue;
            var center = new Vector3(transforms.GetWorldPosition(xform)-SceneOrigin,elevation.PhysicalHeight(shadow.Source,SceneDepth))+shadow.Offset;
            if (!camera.IntersectsSphere(center,shadow.Size.Length()/2))
                continue;
            var texture = PlaneTexture(shadow.Surface);
            var ground = shadow.Kind == CMU3DOutdoorSprite.FountainShadow;
            _billboardCandidates.Add(new(shadow.Source,sprite,xform,default,Angle.Zero,shadow.Yaw,Vector2.One,shadow.Size,
                center,shadow.Offset,false,false,false,ground,shadow.Kind,ground ? -MathF.PI/2 : 0,null,ShadowTexture:texture));
        }
    }
}
