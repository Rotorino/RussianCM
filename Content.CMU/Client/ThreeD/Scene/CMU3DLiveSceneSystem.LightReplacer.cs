using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;
using Robust.Shared.Map.Components;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal static void CountLightReplacer(string? prototype, TransformComponent xform, Dictionary<(EntityUid, Vector2), int> counts)
    {
        if (prototype is not ("RMCLightReplacer" or "RMCLightReplacerEmpty" or "RMCSprayBottleSpaceCleaner"))
            return;
        var pivot = (xform.ParentUid, xform.LocalPosition);
        counts[pivot] = counts.GetValueOrDefault(pivot) + 1;
    }

    internal IReadOnlyList<CMU3DModelPart> LightReplacerParts(EntityUid uid, CMU3DModelPrototype model,
        IReadOnlyList<CMU3DModelPart> ordinary, Dictionary<(EntityUid, Vector2), int>? counts = null)
    {
        var xform = Transform(uid);
        if (counts?.GetValueOrDefault((xform.ParentUid, xform.LocalPosition)) > 1 &&
            _prototypes.TryIndex<CMU3DModelPrototype>(model.ID + "Resting", out var stacked))
            return stacked.Parts;
        if (!TryComp(xform.ParentUid, out MapGridComponent? grid))
            return ordinary;
        var tile = _map.TileIndicesFor(xform.ParentUid, grid, xform.Coordinates);
        foreach (var other in _map.GetAnchoredEntities(xform.ParentUid, grid, tile))
        {
            if (TryComp(other, out MetaDataComponent? meta) && meta.EntityPrototype?.ID == "RMCFoamedAluminiumMetal" &&
                Transform(other).LocalPosition == xform.LocalPosition &&
                TryComp(other, out SpriteComponent? sprite) && sprite.Visible &&
                _prototypes.TryIndex<CMU3DModelPrototype>(model.ID + "Resting", out var resting))
                return resting.Parts;
        }
        return ordinary;
    }
}
