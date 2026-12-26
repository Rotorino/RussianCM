using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.SurveillanceCamera;
using Robust.Client.GameObjects;
using Robust.Shared.Map.Components;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal CMU3DSceneMatch? ShipCameraPose(CMU3DSceneCatalog catalog, CMU3DSceneMatch match,
        EntityUid uid, SpriteComponent sprite)
    {
        if (!match.Exact || !sprite.Visible || sprite.EnableDirectionOverride ||
            !_sprites.LayerMapTryGet((uid,sprite),SurveillanceCameraVisualsKey.Layer,out var index,false) ||
            !_sprites.TryGetLayer((uid,sprite),index,out var layer,false) || !layer.Visible)
            return null;
        return catalog.WithShipCameraState(match,layer.State.Name);
    }

    internal Vector2 CameraMountOffset(CMU3DSceneCatalog catalog, EntityUid uid, CMU3DModelPrototype model,
        float facing, out bool forwardWall)
    {
        forwardWall = false;
        var behind = facing + MathF.PI;
        if (!TryWallMount(uid, model, ref behind, out var adjacent, out var offset, cameraHulls:true))
        {
            if (!model.ID.StartsWith("CMU3DMapColonyCamera", StringComparison.Ordinal))
                return Vector2.Zero;
            forwardWall = true;
            if (TryWallMount(uid, model, ref facing, out var ahead, out offset) && ahead)
                return offset;
            var foot = model.ReferenceDirection switch { 0 => 5, 1 => 13, _ => 9 };
            var normal = new Vector2(MathF.Sin(facing),-MathF.Cos(facing));
            var sourceOffset = normal * (foot / 32f - model.SourceSpriteOffset.Y - .522f);
            return FitFixtureBacking(catalog,uid,model,facing,normal,sourceOffset);
        }
        var distance = model.ID.StartsWith("CMU3DMapColonyCamera", StringComparison.Ordinal)
            ? (adjacent ? 0f : 1f)
            : (adjacent ? -.1f : .9f);
        if (TryComp(uid, out MetaDataComponent? camera) && camera.EntityPrototype?.ID == "CMUSurveillanceCameraBush")
            distance -= .022f; // The Bush fixtures meet the recessed Almayer wall panel.
        return offset + new Vector2(MathF.Sin(facing),-MathF.Cos(facing)) * distance;
    }

    internal Vector2 FitFixtureBacking(CMU3DSceneCatalog catalog, EntityUid uid, CMU3DModelPrototype fixture,
        float facing, Vector2 normal, Vector2 sourceOffset)
    {
        var xform = Transform(uid);
        if (xform.GridUid is not {} gridUid || !TryComp(gridUid,out MapGridComponent? grid))
            return sourceOffset;
        var local = facing - (float)_transform.GetWorldRotation(gridUid).Theta;
        if (MathF.Abs(MathF.Sin(2*local)) > .00001f)
            return sourceOffset;
        var tile = _map.TileIndicesFor(gridUid,grid,xform.Coordinates) +
            new Vector2i((int)MathF.Round(MathF.Sin(local)),(int)MathF.Round(-MathF.Cos(local)));
        var origin = _transform.GetWorldPosition(uid)+sourceOffset;
        var bulb = fixture.ID.StartsWith("CMU3DMapSmallWallLight",StringComparison.Ordinal);
        var plateYaw = CMU3DSceneLayout.RenderYaw(fixture,bulb ? facing-MathF.PI : facing,false,false);
        var plate = bulb ? fixture.Parts : ReverseCameraDepth(fixture.Parts,fixture.ReferenceDirection);
        var travel = float.PositiveInfinity;
        foreach (var other in _map.GetAnchoredEntities(gridUid,grid,tile))
        {
            var id = MetaData(other).EntityPrototype?.ID;
            if (id == null || (bulb
                    ? id is not ("CMWallRock" or "CMWallReinforced" or "CMWallWood" or "WallPlastitaniumIndestructible")
                    : id is not ("RMCWallContainmentEast" or "RMCWindowBunker" or "RMCWindowHangar")) ||
                catalog.Resolve(id) is not { Exact:true } match ||
                !TryComp(other,out SpriteComponent? sprite) || !sprite.Visible)
                continue;
            var backing = match.Model;
            var yaw = CMU3DSceneLayout.RenderYaw(backing,(float)_transform.GetWorldRotation(other).Theta,
                sprite.NoRotation,sprite.SnapCardinals)+(float)sprite.Rotation.Theta;
            IReadOnlyList<CMU3DModelPart> parts = backing.Parts;
            if (backing.ConnectToNeighbours && TryConnections(other,out var mask,out var gridYaw))
            {
                yaw = gridYaw;
                if (!_connectedParts.TryGetValue((backing.ID,mask),out var connected))
                {
                    connected = CMU3DSceneLayout.ConnectedParts(parts,mask,backing.SupportSurface,backing.ConnectionEndInset);
                    _connectedParts[(backing.ID,mask)] = connected;
                }
                parts = connected;
            }
            if (bulb && backing.CornerSurfaces.Length==32 && TryConnections(other,out _,out var cornersYaw,corners:true))
                yaw = cornersYaw;
            var delta = _transform.GetWorldPosition(other)+backing.GroundOffset-origin;
            travel = MathF.Min(travel,CameraBackingTravel(plate,plateYaw,parts,yaw,delta,facing));
        }
        return float.IsFinite(travel) ? sourceOffset+normal*travel : sourceOffset;
    }

    internal static float CameraBackingTravel(IReadOnlyList<CMU3DModelPart> plate,float plateYaw,
        IReadOnlyList<CMU3DModelPart> support,float supportYaw,Vector2 delta,float facing)
    {
        static (Vector3 Min,Vector3 Max) Bounds(CMU3DModelPart p,(float Sin,float Cos) rotation,Vector2 shift)
        {
            p.Bounds(out var min,out var max);
            var (s,c)=rotation;
            var center=(max+min)*.5f;
            var half=(max-min)*.5f;
            var pos=new Vector3(c*center.X-s*center.Y+shift.X,s*center.X+c*center.Y+shift.Y,center.Z);
            var ext=new Vector3(MathF.Abs(c)*half.X+MathF.Abs(s)*half.Y,
                MathF.Abs(s)*half.X+MathF.Abs(c)*half.Y,half.Z);
            return (pos-ext,pos+ext);
        }
        // Local -Y points toward the mounting surface. Test only overlapping
        // height and width intervals, so high lintels and low sills cannot catch the foot.
        var shift=CMU3DSpriteAppearance.RotateOffset(delta,-facing);
        var distance=float.PositiveInfinity;
        var plateRotation=MathF.SinCos(plateYaw-facing);
        var supportRotation=MathF.SinCos(supportYaw-facing);
        var bounds=new (Vector3 Min,Vector3 Max)[plate.Count];
        for (var i=0;i<plate.Count;i++)
            bounds[i]=Bounds(plate[i],plateRotation,Vector2.Zero);
        foreach (var wall in support)
        {
            if (wall.Shape!=CMU3DPartShape.Box)
                continue;
            var (low,high)=Bounds(wall,supportRotation,shift);
            foreach (var (a,b) in bounds)
            {
                if (MathF.Min(b.X,high.X)-MathF.Max(a.X,low.X)>.00001f &&
                    MathF.Min(b.Z,high.Z)-MathF.Max(a.Z,low.Z)>.00001f)
                    distance=MathF.Min(distance,a.Y-high.Y);
            }
        }
        return distance;
    }

    internal static IReadOnlyList<CMU3DModelPart> ReverseCameraDepth(IReadOnlyList<CMU3DModelPart> parts, int? direction)
    {
        var result = new List<CMU3DModelPart>(parts.Count);
        foreach (var part in parts)
        {
            var min = part.Min;
            var max = part.Max;
            if (direction is 0 or 1)
                (min.Y, max.Y) = (-max.Y, -min.Y);
            else
                (min.X, max.X) = (-max.X, -min.X);
            result.Add(new CMU3DModelPart { Label = part.Label, Min = min, Max = max, Color = part.Color });
        }
        return result;
    }

    internal bool HasColonyCameraLayer(EntityUid uid, SpriteComponent sprite)
    {
        return sprite.Visible && !sprite.EnableDirectionOverride &&
            _sprites.LayerMapTryGet((uid,sprite),SurveillanceCameraVisualsKey.Layer,out var index,false) &&
            _sprites.TryGetLayer((uid,sprite),index,out var layer,false) && layer.Visible &&
            layer.State.Name is "camera" or "camera_off" or "camera_in_use";
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DSceneMatch? WithShipCameraState(CMU3DSceneMatch match, string? state)
    {
        if (state == "camera")
            return match;
        var fixedId = match.Model.ID.Replace("CameraSweep", "CameraFixed", StringComparison.Ordinal);
        if (state != "camera1" || !_models.TryGetValue(fixedId,out var fixedModel) ||
            fixedModel.ReferenceState != state || fixedModel.SourceDirections != 8 ||
            fixedModel.ReferenceRsi != match.Model.ReferenceRsi)
            return null;
        return match with { Model = fixedModel };
    }
}
