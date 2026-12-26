using System.Linq;
using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool VentUnitOnGrate(EntityUid uid)
    {
        var machine = Transform(uid);
        foreach (var peer in _ordered)
        {
            if (peer.Meta.EntityPrototype?.ID != "RMCCatwalkHybrisaElevator" || TerminatingOrDeleted(peer.Uid) ||
                !peer.Sprite.Visible || !peer.Sprite.AllLayers.Any(layer => layer.Visible && layer.RsiState.Name == "solidgrate5"))
                continue;
            var grate = Transform(peer.Uid);
            if (grate.Anchored && grate.ParentUid == machine.ParentUid &&
                (grate.LocalPosition == machine.LocalPosition || grate.LocalPosition == machine.LocalPosition + Vector2.UnitX))
                return true;
        }
        return false;
    }

    private bool TryVentUnit(CMU3DSceneCatalog catalog, SpriteComponent sprite, CMU3DModelPrototype selector,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.EnableDirectionOverride ||
            !TrySpriteParts(sprite, selector, out var controls, out key))
            return false;
        var assembled = new List<CMU3DModelPart>(controls);
        for (var i = 1; i < 8; i++)
        {
            if (catalog.VentUnitBand(selector.ID[..^1] + i) is not { } band ||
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
    internal CMU3DModelPrototype? VentUnitBand(string id) => _models.GetValueOrDefault(id);
}
