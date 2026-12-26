using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryStationFood(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var owner = model.ReferencePrototype;
        if (!sprite.Visible || sprite.EnableDirectionOverride || sprite.Color != Color.White ||
            MetaData(sprite.Owner).EntityPrototype?.ID != owner)
            return false;

        var overlay = owner switch
        {
            "FoodSoupMiso" => "miso",
            "FoodSoupStew" => "stew",
            "FoodSoupTomato" => "tomato",
            "FoodSaladCaesar" => "caesar",
            "FoodMeatBearCutletCooked" => "cutlet-alpha",
            _ => null,
        };
        var carton = owner == "EggBoxBroken";
        var open = false;
        var count = 0;
        var index = 0;
        SpriteComponent.Layer? selected = null;
        foreach (var candidate in sprite.AllLayers)
        {
            var i = index++;
            if (!candidate.Visible)
                continue;
            if (candidate is not SpriteComponent.Layer layer)
                return false;
            // Stock food sequences reserve a blank entry until food is added.
            if (owner == "FoodKebabSkewer" && i == 1 && !layer.State.IsValid && layer.Texture == null)
                continue;
            var face = ChargerSnapshot(layer);
            var color = i == 1 && owner == "FoodMeatBearCutletCooked" ? Color.Brown : Color.White;
            if (!face.IdentityTransform || face.Unshaded || face.Color != color || face.Frame != 0 ||
                face.FrameCount != 1 || face.State == null ||
                !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi))
                return false;

            if (carton)
            {
                // ItemCounter reveals a contiguous prefix only when the carton is open.
                if (count == 0)
                {
                    open = i == 1 && face.State == "box-open";
                    if (!open && (i != 0 || face.State != "box-closed"))
                        return false;
                }
                else if (!open || i != count + 1 || count > 12 || face.State != $"box{count}")
                    return false;
                selected = layer;
            }
            else if (i == 0 && face.State == model.ReferenceState)
                selected = layer;
            else if (i != 1 || face.State != overlay)
                return false;
            count++;
        }

        return selected != null && (carton || count == (overlay == null ? 1 : 2)) &&
            CMU3DSpriteAppearance.TryParts(model, Snapshot(selected), sprite.Offset, sprite.Scale,
                (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key);
    }
}
