using System.Numerics;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    internal static CMU3DSceneMatch? MedicalStoragePose(CMU3DSceneCatalog catalog,
        SpriteComponent sprite, CMU3DSceneMatch match)
    {
        var model = match.Model;
        if (model.ID is not ("CMU3DInteriorCMStasisBag" or "CMU3DInteriorCMStasisBagFolded" or
            "CMU3DMapBodyBag" or "CMU3DMapBodyBagFolded" or "CMU3DMapThermalTarpFolded" or
            "CMU3DPortableSurgicalBedCloud"))
            return match;
        if (!match.Exact && model.ID is ("CMU3DMapBodyBag" or "CMU3DMapBodyBagFolded" or "CMU3DMapThermalTarpFolded"))
            return null;
        if (MatchesDroppedLayers(sprite, model, null))
            return match;
        var overlay = model.ID switch
        {
            "CMU3DInteriorCMStasisBag" or "CMU3DMapBodyBag" => "bodybag_open",
            "CMU3DPortableSurgicalBedCloud" => "surgical_up",
            _ => null
        };
        return overlay != null && match.Exact && MatchesDroppedLayers(sprite, model, overlay)
            ? catalog.WithMedicalOverlay(match, overlay) : null;
    }

    private static bool MatchesDroppedLayers(SpriteComponent sprite, CMU3DModelPrototype model, string? overlay)
    {
        if (sprite.Scale != Vector2.One || sprite.Offset != Vector2.Zero || sprite.Rotation != Angle.Zero ||
            sprite.Color != Color.White)
            return false;
        var count = 0;
        foreach (var entry in sprite.AllLayers)
        {
            if (!entry.Visible || entry.Color.A <= 0 || !entry.RsiState.IsValid && entry.Texture == null)
                continue;
            if (count >= (overlay == null ? 1 : 2) || entry is not SpriteComponent.Layer layer ||
                layer.State.Name != (count == 0 ? model.ReferenceState : overlay) ||
                !CMU3DSourceReference.Matches(layer.ActualRsi?.Path.ToString(), model.ReferenceRsi) ||
                !Snapshot(layer).IdentityTransform || layer.Color != Color.White ||
                layer.DirOffset != SpriteComponent.DirectionOffset.None || layer.CopyToShaderParameters != null)
                return false;
            count++;
        }
        return count == (overlay == null ? 1 : 2);
    }
}

public sealed partial class CMU3DSceneCatalog
{
    internal CMU3DSceneMatch? WithMedicalOverlay(CMU3DSceneMatch match, string overlay)
    {
        var id = match.Model.ID == "CMU3DMapBodyBag" ? "CMU3DMapBodyBagOpen" :
            overlay == "bodybag_open" ? "CMU3DMapStasisBagOpen" : "CMU3DMapOccupiedSurgicalBed";
        if (!_models.TryGetValue(id, out var pose) || pose.ReferenceState != overlay ||
            pose.ReferencePrototype != match.Model.ReferencePrototype)
            return null;
        return match with { Model = pose };
    }
}
