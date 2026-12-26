using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryMusicBox(CMU3DSceneCatalog catalog, SpriteComponent sprite, CMU3DModelPrototype selector,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.EnableDirectionOverride ||
            !TrySpriteParts(sprite, selector, out var controls, out key))
            return false;
        var assembled = new List<CMU3DModelPart>(controls);
        foreach (var suffix in new[] { "Crown", "Grille", "Base" })
        {
            if (catalog.JukeboxBand("CMU3DMapMusicBox" + suffix) is not { } band ||
                band.ReferencePrototype != selector.ReferencePrototype ||
                !TrySpriteParts(sprite, band, out var layer, out var frame) || frame != key)
                return false;
            assembled.AddRange(layer);
        }
        parts = assembled;
        return true;
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? JukeboxBand(string id) => _models.GetValueOrDefault(id);
}
