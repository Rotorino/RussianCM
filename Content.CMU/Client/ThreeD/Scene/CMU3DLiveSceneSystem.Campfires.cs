using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal bool TryCampfire(CMU3DSceneCatalog catalog, EntityUid uid, SpriteComponent sprite,
        CMU3DSceneMatch source, out CMU3DSceneMatch selected, out IReadOnlyList<CMU3DModelPart> parts,
        out string key)
    {
        selected = source;
        parts = [];
        key = string.Empty;
        if (!source.Exact || !_sprites.LayerMapTryGet((uid, sprite), "burning", out var index, false))
            return false;
        if (source.Model.ID == "CMU3DCampfireCloud")
        {
            if (catalog.BurningCampfire(source) is not { } burning)
                return false;
            selected = burning;
        }
        return TryCaseOverlay(uid, sprite, selected.Model, index, source.Model.ReferenceState,
            "burning", out parts, out key, noRotation: true);
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DSceneMatch? BurningCampfire(CMU3DSceneMatch source) =>
        _models.TryGetValue("CMU3DMapBurningCampfire", out var model) ? source with { Model = model } : null;
}
