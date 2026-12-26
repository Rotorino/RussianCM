using Content.Client.Paper;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryLetterhead(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var owner = model.ReferencePrototype;
        if (owner == null || MetaData(sprite.Owner).EntityPrototype?.ID != owner ||
            model.ID != "CMU3DMapLetterhead" + owner || sprite.Color != Color.White ||
            !sprite.Visible || sprite.EnableDirectionOverride)
            return false;

        var header = owner switch
        {
            "CMUPaperARBITER" => "arbiter_letterhead",
            "CMUPaperFBI" => "fbi_letterhead",
            "CMUPaperIHRO" => "ihro_letterhead",
            "CMUPaperSEEGSON" => "seegson_letterhead",
            "CMUPaperUN" => "un_letterhead",
            _ => null,
        };
        var tint = owner switch
        {
            "CMUPaperCream" => Color.FromHex("#e3cfae"),
            "CMUPaperYellow" => Color.FromHex("#dcbc65"),
            _ => Color.White,
        };
        var writing = owner switch
        {
            "CMUResearchGrant" => "paper_wy_grant",
            "CMUWYPaper" => "paper_wy_words",
            "CMUPaperCream" or "CMUPaperYellow" => "paper_words",
            _ => header == null ? null : "paper_faction_words",
        };
        if (writing == null ||
            !_sprites.LayerMapTryGet((sprite.Owner, sprite), PaperVisualLayers.Writing, out var words, false) || words != 1 ||
            !_sprites.LayerMapTryGet((sprite.Owner, sprite), PaperVisualLayers.Stamp, out var stamp, false) ||
            stamp != (header == null ? 2 : 3))
            return false;

        // PaperVisualizerSystem can replace the stamp state. A visible stamp
        // or an additional effect must keep the original sprite.
        var index = 0;
        CMU3DButtonLayer selected = default;
        foreach (var layer in sprite.AllLayers)
        {
            var slot = index++;
            if (!layer.Visible)
            {
                if (slot == 0 || slot == 2 && header != null)
                    return false;
                continue;
            }
            if (slot >= stamp || layer is not SpriteComponent.Layer actual ||
                actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                actual.AnimationFrame != 0)
                return false;
            var face = Snapshot(actual);
            var expected = slot == 0 ? model.ReferenceState : slot == 1 ? writing : header;
            if (face.State != expected || !face.IdentityTransform || face.Color != (slot == 2 ? Color.White : tint) ||
                face.Rsi == null || !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi))
                return false;
            // The tint and header are baked in both poses.
            if (slot < 2)
                selected = face with { Color = Color.White };
        }
        return index > stamp && CMU3DSpriteAppearance.TryParts(model, selected, sprite.Offset, sprite.Scale,
            (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }
}
