using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryStreetFleet(CMU3DSceneCatalog catalog, SpriteComponent sprite, CMU3DModelPrototype selector,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        if (!sprite.Visible || sprite.EnableDirectionOverride ||
            !TrySpriteParts(sprite, selector, out var controls, out key))
            return false;
        var assembled = new List<CMU3DModelPart>(controls);
        var count = selector.ReferencePrototype switch
        {
            "AU14PropVehicleBlueVan" => 7,
            "AU14PropVehicleMaintenanceVan" or "AU14PropVehiclePizzaVan" or "AU14PropVehicleWhiteVan" => 9,
            _ => 0,
        };
        if (count == 0)
            return false;
        for (var i = 1; i < count; i++)
        {
            if (catalog.StreetFleetBand(selector.ID[..^2] + i.ToString("D2", System.Globalization.CultureInfo.InvariantCulture)) is not { } band ||
                band.ReferencePrototype != selector.ReferencePrototype || band.ReferenceDirection != selector.ReferenceDirection ||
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
    internal CMU3DModelPrototype? StreetFleetBand(string id) => _models.GetValueOrDefault(id);
}
