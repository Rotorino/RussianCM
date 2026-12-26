using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.Client.CMU14.ThreeD.Scene;

public sealed partial class CMU3DLiveSceneSystem
{
    private bool TryDecorativeCandle(SpriteComponent sprite, CMU3DModelPrototype model,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var uid = sprite.Owner;
        if (!sprite.Visible || sprite.Color != Color.White || !sprite.NoRotation || sprite.SnapCardinals ||
            sprite.EnableDirectionOverride || sprite.GranularLayersRendering || _sprites.GetPostShaders(sprite).Count != 0 ||
            MetaData(uid).EntityPrototype?.ID != model.ReferencePrototype ||
            !_sprites.TryGetLayer((uid, sprite), 0, out var wax, false) ||
            !_sprites.TryGetLayer((uid, sprite), 1, out var flame, false))
            return false;

        foreach (var layer in sprite.AllLayers)
            if (layer.Visible && layer != wax && layer != flame)
                return false;

        var small = model.ID == "CMU3DMapCandleBlueSmallInfinite";
        var tint = model.ID switch
        {
            "CMU3DMapCandleInfinite" => "#decb8e",
            "CMU3DMapCandleBlackInfinite" => "#1b1724",
            _ => "#425d7d",
        };
        var body = ChargerSnapshot(wax);
        var fire = ChargerSnapshot(flame);
        if (!body.Visible || !fire.Visible || !body.IdentityTransform || !fire.IdentityTransform ||
            body.Unshaded || !fire.Unshaded || body.Color != Color.FromHex(tint) || fire.Color != Color.White ||
            body.FrameCount != 1 || body.Frame != 0 || body.State != (small ? "candle-small" : "candle-big") ||
            fire.State != (small ? "fire-small" : "fire-big") || body.Rsi == null ||
            !CMU3DSourceReference.Matches(body.Rsi, model.ReferenceRsi))
            return false;

        // The flame alone owns animation. Its unshaded material is baked per frame.
        return CMU3DSpriteAppearance.TryParts(model, Snapshot(flame) with { IdentityTransform = true },
            sprite.Offset, sprite.Scale, (float)sprite.Rotation.Theta, 1, fire.FrameCount, false, out parts, out key);
    }
}
