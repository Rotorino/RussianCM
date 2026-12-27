using System.Collections.Generic;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Graphics.RSI;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    // Match the paper, binding, decoration and printed layers baked by author_map_books.py.
    private static readonly Dictionary<string, (string State, Color Tint)[]> BookLayers = new()
    {
        ["BookAtmosDistro"] = [
            ("paper", Color.White),
            ("cover_base", Color.FromHex("#366ed6")),
            ("decor_wingette", Color.FromHex("#2739b0")),
            ("icon_atmos", Color.White),
            ("icon_corner", Color.Gold)],
        ["BookBartendersManual"] = [
            ("paper", Color.White),
            ("cover_base", Color.FromHex("#004848")),
            ("decor_wingette", Color.FromHex("#006666")),
            ("icon_bar", Color.White)],
        ["BookBase"] = [
            ("paper", Color.White),
            ("cover_base", Color.FromHex("#332d27")),
            ("decor_wingette", Color.FromHex("#453f3a")),
            ("icon_text", Color.White),
            ("overlay_null", Color.White)],
        ["BookEngineersHandbook"] = [
            ("paper", Color.White),
            ("cover_base", Color.FromHex("#6c4718")),
            ("decor_wingette", Color.FromHex("#b5913c")),
            ("icon_wrench", Color.White),
            ("icon_corner", Color.Gold)],
        ["BookMedicalReferenceBook"] = [
            ("paper", Color.White),
            ("cover_base", Color.FromHex("#cccccc")),
            ("decor_wingette", Color.FromHex("#f7f7f7")),
            ("icon_medical", Color.FromHex("#58abcc"))],
        ["BookScientistsGuidebook"] = [
            ("paper", Color.White),
            ("cover_base", Color.FromHex("#542485")),
            ("decor_wingette_circle", Color.FromHex("#be69f0")),
            ("icon_dna", Color.White)],
        ["BookSecurity"] = [
            ("paper", Color.White),
            ("cover_base", Color.FromHex("#ab1515")),
            ("decor_wingette", Color.FromHex("#e05334")),
            ("icon_stunbaton", Color.White)],
        ["BookSpaceLaw"] = [
            ("paper", Color.White),
            ("cover_strong", Color.FromHex("#87011c")),
            ("icon_law", Color.FromHex("#f7d61a"))],
    };

    private bool TryPrintedBook(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (model.ReferencePrototype is not { } source || !BookLayers.TryGetValue(source, out var layers) ||
            sprite.EnableDirectionOverride || !sprite.Visible || sprite.Color != Color.White)
            return false;

        SpriteComponent.Layer? paper = null;
        var index = 0;
        foreach (var layer in sprite.AllLayers)
        {
            if (!layer.Visible)
                continue;
            if (index >= layers.Length || layer is not SpriteComponent.Layer actual ||
                actual.State.Name != layers[index].State || actual.Color != layers[index].Tint ||
                actual.ActualState is not { RsiDirections: RsiDirectionType.Dir1, DelayCount: 1 } ||
                actual.DirOffset != SpriteComponent.DirectionOffset.None || actual.CopyToShaderParameters != null ||
                !Snapshot(actual).IdentityTransform || actual.AnimationFrame != 0 ||
                !CMU3DSourceReference.Matches(((ISpriteLayer)actual).ActualRsi?.Path.ToString(), model.ReferenceRsi))
                return false;
            paper ??= actual;
            index++;
        }
        return paper != null && index == layers.Length &&
               CMU3DSpriteAppearance.TryParts(model, Snapshot(paper), sprite.Offset, sprite.Scale,
                   (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }
}
