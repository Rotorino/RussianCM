using Content.Client.Paper;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryOfficePaper(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var owner = model.ReferencePrototype;
        if (owner == null || MetaData(sprite.Owner).EntityPrototype?.ID != owner ||
            !sprite.Visible || sprite.EnableDirectionOverride || sprite.Color != Color.White)
            return false;

        var folder = owner is "BoxFolderGreen" or "BoxFolderBlueThreePapers";
        if (!folder && owner != "AU14IEDGuide")
            return false;
        var tint = owner switch
        {
            "BoxFolderGreen" => Color.FromHex("#43bc38"),
            "BoxFolderBlueThreePapers" => Color.FromHex("#355d99"),
            _ => Color.White,
        };
        // ItemMapper reserves the document layer on the first appearance
        // event. The folder base remains valid before that event.
        var index = 0;
        CMU3DButtonLayer selected = default;
        foreach (var layer in sprite.AllLayers)
        {
            var slot = index++;
            if (!layer.Visible)
            {
                if (slot == 0 || folder && slot == 1)
                    return false;
                continue;
            }
            if (layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                actual.AnimationFrame != 0)
                return false;
            var face = Snapshot(actual);
            var expected = (folder,slot) switch
            {
                (true,0) => "folder-colormap",
                (true,1) => "folder-base",
                (true,2) => "folder-overlay-paper",
                (false,0) => "paper",
                (false,1) => "paper_words",
                _ => null,
            };
            if (expected == null || face.State != expected || !face.IdentityTransform ||
                face.Color != (slot == 0 ? tint : Color.White) || face.Rsi == null ||
                !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi))
                return false;
            if (slot == (folder ? 2 : 1))
            {
                int actualSlot;
                var mapped = folder
                    ? _sprites.LayerMapTryGet((sprite.Owner, sprite), "folder-overlay-paper", out actualSlot, false)
                    : _sprites.LayerMapTryGet((sprite.Owner, sprite), PaperVisualLayers.Writing, out actualSlot, false);
                if (!mapped || actualSlot != slot)
                    return false;
            }
            if (!folder || slot != 1)
                selected = face with { Color = Color.White };
        }
        return index >= 2 && CMU3DSpriteAppearance.TryParts(model, selected, sprite.Offset, sprite.Scale,
            (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }
}
