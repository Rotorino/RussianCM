using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryDeckStand(CMU3DSceneCatalog catalog, SpriteComponent sprite,
        CMU3DModelPrototype model, out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.EnableDirectionOverride || !sprite.SnapCardinals ||
            !TrySpriteParts(sprite, model, out var first, out key))
            return false;

        var result = new List<CMU3DModelPart>(first);
        for (var i = 1; i < 3; i++)
        {
            if (catalog.DeckStandSection(model.ID[..^1] + i) is not { } section ||
                section.ReferencePrototype != model.ReferencePrototype ||
                section.ReferenceRsi != model.ReferenceRsi || section.ReferenceState != model.ReferenceState ||
                !TrySpriteParts(sprite, section, out var next, out var pose) || pose != key)
                return false;
            result.AddRange(next);
        }
        parts = result;
        return true;
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DModelPrototype? DeckStandSection(string id) => _models.GetValueOrDefault(id);
}
