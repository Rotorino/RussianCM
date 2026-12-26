using System.Numerics;
using Content.Client.IconSmoothing;
using Content.Client.Power;
using Content.Shared.CMU14.ThreeD;
using Content.Shared.Radio;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;
using Robust.Shared.Map.Components;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private Vector2 IntercomMountOffset(EntityUid uid, Vector2 localOffset, ref float yaw)
    {
        var shift = CMU3DSpriteAppearance.RotateOffset(localOffset,yaw);
        if (TryComp(uid,out TransformComponent? xform) && xform.GridUid is {} gridId &&
            TryComp(gridId,out MapGridComponent? grid))
        {
            var gridYaw=(float)_transform.GetWorldRotation(gridId).Theta;
            var tile=_map.TileIndicesFor(gridId,grid,xform.Coordinates);
            var center=_map.GridTileToWorldPos(gridId,grid,tile);
            var origin=_transform.GetWorldPosition(xform);
            var relative=CMU3DSpriteAppearance.RotateOffset(origin+shift-center,-gridYaw)/grid.TileSize;
            var target=tile+new Vector2i((int)MathF.Floor(relative.X+.5f),(int)MathF.Floor(relative.Y+.5f));
            foreach (var other in _map.GetAnchoredEntities(gridId,grid,target))
            {
                if (!TryComp(other,out IconSmoothComponent? smooth) || !smooth.Enabled || smooth.SmoothKey!="walls")
                    continue;
                center=_map.GridTileToWorldPos(gridId,grid,target);
                var toward=CMU3DSpriteAppearance.RotateOffset(origin-center,-gridYaw);
                if (MathF.Abs(toward.X)+MathF.Abs(toward.Y)>.00001f)
                {
                    var axis=MathF.Abs(toward.X)>MathF.Abs(toward.Y)
                        ? new Vector2(MathF.Sign(toward.X),0) : new Vector2(0,MathF.Sign(toward.Y));
                    yaw=gridYaw+MathF.Atan2(axis.X,-axis.Y);
                }
                var normal=new Vector2(MathF.Sin(yaw),-MathF.Cos(yaw));
                return shift+normal*Vector2.Dot(center-origin-shift,normal);
            }
        }
        return shift-.478f*new Vector2(MathF.Sin(yaw),-MathF.Cos(yaw));
    }

    internal bool TryIntercomParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.NoRotation || sprite.SnapCardinals || sprite.EnableDirectionOverride ||
            sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            sprite.Scale != Vector2.One || sprite.Rotation != Angle.Zero ||
            !float.IsFinite(sprite.Offset.X) || !float.IsFinite(sprite.Offset.Y) ||
            !_sprites.TryGetLayer((uid,sprite),0,out var basis,false) || !basis.Visible ||
            !Snapshot(basis).IdentityTransform || basis.State.Name != "intercom-p" ||
            !_sprites.LayerMapTryGet((uid,sprite),PowerDeviceVisualLayers.Powered,out var pi,false) ||
            !_sprites.LayerMapTryGet((uid,sprite),RadioDeviceVisualLayers.Broadcasting,out var bi,false) ||
            !_sprites.LayerMapTryGet((uid,sprite),RadioDeviceVisualLayers.Speaker,out var si,false) ||
            pi<=0 || bi<=pi || si<=bi ||
            !_sprites.TryGetLayer((uid,sprite),pi,out var power,false) || power.State.Name!="intercom" ||
            !_sprites.TryGetLayer((uid,sprite),bi,out var broadcast,false) || broadcast.State.Name!="broadcasting" ||
            !_sprites.TryGetLayer((uid,sprite),si,out var speaker,false) || speaker.State.Name!="speaker")
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer != basis && layer != power && layer != broadcast && layer != speaker)
            {
                if (layer.Visible && (layer.RsiState.IsValid || layer.Texture != null))
                    return false;
                continue;
            }
            if (layer is not SpriteComponent.Layer actual || actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1 } state ||
                state.DelayCount != (layer==power ? 12 : 1) || actual.Texture != null || actual.Color != Color.White ||
                actual.Scale != Vector2.One || actual.Offset != Vector2.Zero || actual.Rotation != Angle.Zero ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                layer!=basis && actual.ShaderPrototype!="unshaded" ||
                !CMU3DSourceReference.Matches(((ISpriteLayer)actual).ActualRsi?.Path.ToString(),model.ReferenceRsi))
                return false;
        }
        var selected = power.Visible ? power : basis;
        if (!CMU3DSpriteAppearance.TryParts(model, Snapshot(selected) with { IdentityTransform = true },
                Vector2.Zero, Vector2.One, 0, 1, selected.ActualState!.DelayCount, false, out parts, out key))
            return false;
        if (broadcast.Visible || speaker.Visible)
        {
            var result = new List<CMU3DModelPart>(parts);
            foreach (var indicator in new[] { broadcast, speaker })
            {
                if (!indicator.Visible)
                    continue;
                var name = indicator.State.Name!;
                if (!model.SpriteStates.TryGetValue(name,out var pose) || pose.Frames.Count!=1)
                    return false;
                var lamp = pose.Frames[0].Parts[^1];
                if (!lamp.Unshaded || lamp.Label!=name)
                    return false;
                result.Add(lamp);
                key += ":"+name;
            }
            parts = result;
        }
        return true;
    }
}
