using System.Linq;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryPocketLighter(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var uid = sprite.Owner;
        if (!sprite.Visible || sprite.Color != Color.White || sprite.EnableDirectionOverride ||
            MetaData(uid).EntityPrototype?.ID != model.ReferencePrototype)
            return false;

        var names = new[] { "base", "top", "open", "flame" };
        var layers = new SpriteComponent.Layer[4];
        for (var i = 0; i < names.Length; i++)
        {
            if (!_sprites.LayerMapTryGet((uid, sprite), names[i], out var index, false) || index != i ||
                !_sprites.TryGetLayer((uid, sprite), index, out var layer, false))
                return false;
            layers[i] = layer;
        }
        if (sprite.AllLayers.Any(layer => layer.Visible && !layers.Contains(layer)))
            return false;

        var cheap = model.ReferencePrototype == "RMCLighter";
        var shell = layers[0].State.Name;
        if (cheap ? shell is not ("lighter_c" or "lighter_r" or "lighter_g" or "lighter_y" or "lighter_u") : shell != "closed")
            return false;
        var lid = cheap ? shell + "_on" : "open";
        var raised = !layers[0].Visible;
        if (layers[1].Visible != raised || layers[2].Visible != raised ||
            layers[1].State.Name != lid || layers[2].State.Name != lid)
            return false;

        for (var i = 0; i < 3; i++)
        {
            var face = ChargerSnapshot(layers[i]);
            if (!face.IdentityTransform || face.Unshaded || face.Color != Color.White ||
                face.FrameCount != 1 || face.Frame != 0 ||
                !CMU3DSourceReference.Matches(face.Rsi, model.ReferenceRsi))
                return false;
        }
        // The two raised lid layers have identical opaque artwork.
        var body = layers[raised ? 2 : 0];
        if (!CMU3DSpriteAppearance.TryParts(model, Snapshot(body), sprite.Offset, sprite.Scale,
                (float)sprite.Rotation.Theta, 1, 1, false, out parts, out key))
            return false;
        if (!layers[3].Visible)
            return true;

        var fire = ChargerSnapshot(layers[3]);
        if (!fire.IdentityTransform || !fire.Unshaded || fire.Color != Color.White ||
            fire.State != "lighter_flame" || !CMU3DSpriteAppearance.TryParts(model,
                Snapshot(layers[3]) with { IdentityTransform = true }, sprite.Offset, sprite.Scale,
                (float)sprite.Rotation.Theta, 1, fire.FrameCount, false, out var animation, out var frame))
            return false;
        // The cheap variant has a RandomSprite group. Preserve its current color.
        parts = [..parts, ..animation.Where(p => p.Label == "Flame")];
        key += ":" + frame;
        return true;
    }
}
