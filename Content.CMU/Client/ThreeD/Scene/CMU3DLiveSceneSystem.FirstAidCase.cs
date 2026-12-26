using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryFirstAidWallPlacement(CMU3DSceneCatalog catalog,EntityUid uid,CMU3DModelPrototype model,
        IReadOnlyList<CMU3DModelPart> parts,float yaw,out Vector2 translation)
    {
        var source = new Vector2(-MathF.Sin(yaw),MathF.Cos(yaw)) * .875f;
        CollectRearWalls(uid,model,source,catalog:catalog);
        translation = default;
        var best = float.NegativeInfinity;
        foreach (var wall in _surfaceRearWalls)
        {
            if (wall.Delta.LengthSquared() > .25f*.25f ||
                !CMU3DSceneLayout.TryBackWallMountOffset(parts,yaw,wall.Parts,wall.Yaw,wall.Delta,
                    out var offset,flushSign:true))
                continue;
            var depth = Vector2.Dot(offset,-source);
            if (depth <= best)
                continue;
            best = depth;
            translation = source + offset;
        }
        return float.IsFinite(best);
    }

    internal bool TryFirstAidCaseParts(EntityUid uid,SpriteComponent sprite,CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts,out string key,bool translated=false)
    {
        parts=[];
        key=string.Empty;
        if (!sprite.Visible || sprite.EnableDirectionOverride ||
            !CMU3DSpriteAppearance.SupportsRotation(model,sprite.NoRotation,sprite.SnapCardinals,
                sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count>0) ||
            !_sprites.TryGetLayer((uid,sprite),0,out var basis,false) || !basis.Visible || basis.State.Name!=model.ReferenceState ||
            !_sprites.LayerMapTryGet((uid,sprite),"openLayer",out var index,false) || index<=0 ||
            !_sprites.TryGetLayer((uid,sprite),index,out var opened,false) || opened.State.Name!="kit_empty")
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer!=basis && layer!=opened)
            {
                if (layer.Visible && (layer.RsiState.IsValid || layer.Texture!=null))
                    return false;
                continue;
            }
            if (layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { RsiDirections:RsiDirectionType.Dir1, DelayCount:1 } ||
                actual.DirOffset!=SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters!=null ||
                !Snapshot(actual).IdentityTransform || actual.Color!=Color.White || actual.AnimationFrame!=0 ||
                !CMU3DSourceReference.Matches(((ISpriteLayer)actual).ActualRsi?.Path.ToString(),model.ReferenceRsi))
                return false;
        }
        return CMU3DSpriteAppearance.TryParts(model,Snapshot(opened.Visible ? opened : basis),translated ? default : sprite.Offset,
            sprite.Scale,(float)sprite.Rotation.Theta,1,1,false,out parts,out key);
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DSceneMatch? FirstAidWallCase(CMU3DSceneMatch match) =>
        match.Exact && _models.TryGetValue("CMU3DMapFirstAidWallCase",out var wall) ? match with { Model=wall } : null;
}
