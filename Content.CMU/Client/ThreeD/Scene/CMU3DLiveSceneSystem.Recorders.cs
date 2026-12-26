using Content.Shared._RMC14.UniversalRecorder;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryRecorderParts(EntityUid uid, SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts=[];
        key=string.Empty;
        if (!sprite.Visible || sprite.EnableDirectionOverride)
            return false;
        if (model.ID=="CMU3DMapUniversalRecorder")
        {
            return _sprites.LayerMapTryGet((uid,sprite),UniversalRecorderVisualLayers.Base,out var index,false) &&
                   _sprites.TryGetLayer((uid,sprite),index,out var housing,false) && housing.Visible && housing.Color==Color.White &&
                   housing.ActualState!=null && housing.State.Name is ("taperecorder_idle" or "taperecorder_empty" or
                       "taperecorder_recording" or "taperecorder_playing") &&
                   TrySpriteParts(sprite,model,out parts,out key);
        }
        if (!CMU3DSpriteAppearance.SupportsRotation(model,sprite.NoRotation,sprite.SnapCardinals,
                sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count>0) ||
            !_sprites.LayerMapTryGet((uid,sprite),UniversalRecorderTapeVisualLayers.Base,out var basisIndex,false) ||
            !_sprites.LayerMapTryGet((uid,sprite),UniversalRecorderTapeVisualLayers.Ribbon,out var ribbonIndex,false) ||
            ribbonIndex<=basisIndex || !_sprites.TryGetLayer((uid,sprite),basisIndex,out var basis,false) ||
            !_sprites.TryGetLayer((uid,sprite),ribbonIndex,out var ribbon,false) ||
            basis.State.Name is not ("cassette_regulation" or "cassette_flip") || ribbon.State.Name!="ribbon_overlay")
            return false;
        foreach (var layer in sprite.AllLayers)
        {
            if (layer!=basis && layer!=ribbon && layer.Visible && (layer.RsiState.IsValid || layer.Texture!=null))
                return false;
        }
        bool SourceLayer(SpriteComponent.Layer layer) =>
            layer.ActualState is { RsiDirections:RsiDirectionType.Dir1, DelayCount:1 } &&
            layer.DirOffset==SpriteComponent.DirectionOffset.None && layer.CopyToShaderParameters==null &&
            layer.AnimationFrame==0 && Snapshot(layer).IdentityTransform && layer.Color==Color.White &&
            CMU3DSourceReference.Matches(((ISpriteLayer)layer).ActualRsi?.Path.ToString(),model.ReferenceRsi);
        if (!SourceLayer(basis) || !SourceLayer(ribbon) ||
            !CMU3DSpriteAppearance.TryParts(model,Snapshot(basis),sprite.Offset,sprite.Scale,(float)sprite.Rotation.Theta,
                1,1,false,out parts,out key))
            return false;
        if (ribbon.Visible)
        {
            if (!CMU3DSpriteAppearance.TryParts(model,Snapshot(ribbon),sprite.Offset,sprite.Scale,(float)sprite.Rotation.Theta,
                    1,1,false,out var strands,out _))
                return false;
            parts=[..parts,..strands];
            key+=":ribbon";
        }
        return true;
    }
}
